"""FastAPI app factory. Run: uvicorn app.main:app --reload  (from backend/)"""
from __future__ import annotations

import logging
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .config import Settings, STUB_BANNER
from .enums import CONTRACT_VERSION
from .providers.mock_cv import MockCVProvider
from .providers.mock_nlp import MockNLPProvider, StubMismatchProvider
from .repositories.memory_stub import InMemoryStubRepository
from .logging_utils import configure_logging, log_event
from .routers import health, listings, images
from .services.image_store import ImageStore
from .services.orchestrator import AssessmentOrchestrator
from .services.suggestion_engine import SuggestedFixEngine
from .services.suggestion_templates import REAL_VOCABULARY

log = logging.getLogger("smartlisting")


_RID = re.compile(r"^[A-Za-z0-9._\-]{1,64}$")


def _err(status: int, code: str, message: str, details=None, planned_for=None, request: Request | None = None) -> JSONResponse:
    rid = getattr(request.state, "request_id", None) if request is not None else None
    body = {"error": {"code": code, "message": message, "details": details, "planned_for": planned_for,
                      "request_id": rid}}
    if status >= 400:
        log_event("request_error", request_id=rid, error_code=code, status=status,
                  contract_version=CONTRACT_VERSION)
    return JSONResponse(status_code=status, content=body, headers={"X-Request-ID": rid} if rid else None)


def create_app(cv=None, nlp=None, mismatch=None, repo=None, settings: Settings | None = None,
               clock: Callable[[], datetime] | None = None,
               timer: Callable[[], float] | None = None) -> FastAPI:
    app = FastAPI(title="SmartListing Copilot API", version=CONTRACT_VERSION,
                  description=f"Contract {CONTRACT_VERSION} is a DRAFT. "
                              "SQLite storage is configurable independently from mock CV/NLP providers. "
                              "Stub repositories still return 501 for seller decisions.")
    app.state.settings = settings or Settings()
    provider_mode = app.state.settings.provider_mode.upper()
    app.state.image_store = ImageStore(app.state.settings.image_upload_root, app.state.settings.image_min_side,
                                       app.state.settings.image_min_luminance, app.state.settings.image_min_edge_variance)
    if provider_mode not in {"STUB", "REAL_NLP", "REAL"}:
        raise ValueError("SMARTLISTING_PROVIDER_MODE must be STUB, REAL_NLP or REAL")
    if provider_mode == "REAL":
        from .providers.cv_loader import load_real_cv
        if cv is None and app.state.settings.cv_factory == "app.providers.real_cv:M3CVProvider":
            from .providers.real_cv import M3CVProvider
            cv = M3CVProvider(image_root=app.state.settings.image_upload_root,
                              comparison_color_threshold=app.state.settings.color_confidence_threshold)
        app.state.cv = load_real_cv(app.state.settings.cv_factory, cv)
    else:
        app.state.cv = cv if cv is not None else MockCVProvider()
    if provider_mode in {"REAL_NLP", "REAL"}:
        from .providers.real_nlp import RealNLPProvider
        from .providers.canonical import CanonicalMismatchProvider
        if nlp is None and provider_mode == "REAL":
            from .providers.catalog_nlp import CatalogTitleNLPProvider
            nlp = CatalogTitleNLPProvider()
        app.state.nlp = nlp or RealNLPProvider()
        app.state.mismatch = mismatch or CanonicalMismatchProvider(
            type_threshold=app.state.settings.type_confidence_threshold,
            color_threshold=app.state.settings.color_confidence_threshold,
            cross_master_severity=app.state.settings.cross_master_severity)
    else:
        app.state.nlp = nlp or MockNLPProvider()
        app.state.mismatch = mismatch or StubMismatchProvider()
    if provider_mode == "REAL" and any(p.meta.is_stub for p in (app.state.nlp, app.state.mismatch)):
        raise ValueError("REAL mode requires non-stub NLP and mismatch providers")
    if repo is not None:
        app.state.repo = repo
        app.state.owns_repo = False
    elif app.state.settings.mode.upper() == "SQLITE":
        from .repositories.sqlite_repository import SqliteRepository
        app.state.repo = SqliteRepository(app.state.settings.sqlite_path)
        app.state.owns_repo = True
    elif app.state.settings.mode.upper() == "STUB":
        app.state.repo = InMemoryStubRepository()
        app.state.owns_repo = True
    else:
        raise ValueError("SMARTLISTING_STORAGE_MODE must be SQLITE or STUB")

    if app.state.owns_repo:
        @app.on_event("shutdown")
        def _close_repo():
            close = getattr(app.state.repo, "close", None)
            if close is not None:
                close()
    app.state.clock = clock or (lambda: datetime.now(timezone.utc))  # injectable for deterministic tests/examples
    app.state.timer = timer or time.perf_counter
    cfg = app.state.settings
    app.state.orchestrator = AssessmentOrchestrator(
        app.state.cv, app.state.nlp, app.state.mismatch, policy=cfg.review_policy, clock=app.state.clock,
        timer=app.state.timer, timeout=cfg.provider_timeout_seconds,
        supported_product_types=cfg.supported_product_types,
        suggestion_engine=SuggestedFixEngine(cfg.suggestion,
            vocabulary=REAL_VOCABULARY if provider_mode == "REAL" else None))
    configure_logging()
    stub_count = sum(p.meta.is_stub for p in (app.state.cv, app.state.nlp, app.state.mismatch))
    app.state.stub_mode = bool(stub_count)
    app.state.banner = (STUB_BANNER if stub_count == 3 else
        "MIXED PROVIDERS - at least one provider is STUB; not real multimodal inference." if stub_count else
        "REAL PROVIDERS REGISTERED - no model-evaluation claim; see provider metadata.")

    app.description = f"**{app.state.banner}** " + app.description

    @app.middleware("http")
    async def _request_id(request: Request, call_next):
        h = request.headers.get("x-request-id", "")
        request.state.request_id = h if _RID.match(h) else uuid.uuid4().hex[:16]
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        details = [{"loc": [str(x) for x in e["loc"]], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
        path = request.url.path
        if path == "/assess":
            code = "INVALID_LISTING_INPUT"
        elif path.endswith("/decisions"):
            code = "INVALID_SELLER_DECISION"
        elif path == "/review-queue":
            code = "INVALID_QUEUE_FILTER"
        else:
            code = "VALIDATION_ERROR"
        return _err(422, code, "Request failed validation", details, request=request)

    @app.exception_handler(HTTPException)
    async def _http(request: Request, exc: HTTPException):
        d = exc.detail
        if isinstance(d, dict) and "code" in d:
            return _err(exc.status_code, d["code"], d.get("message", ""), details=d.get("details"), planned_for=d.get("planned_for"), request=request)
        return _err(exc.status_code, "HTTP_ERROR", str(d), request=request)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("unhandled error")  # trace stays server-side only
        return _err(500, "INTERNAL_ERROR", "Unexpected server error", request=request)

    app.include_router(images.router)
    app.include_router(health.router)
    app.include_router(listings.router)
    return app


app = create_app()
