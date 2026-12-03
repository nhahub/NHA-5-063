from __future__ import annotations

from fastapi import APIRouter, Request

from ..api_models import HealthResponse, ProviderStatus, StorageInfo
from ..enums import ProcessingMode

router = APIRouter(tags=["health"])


def _ps(p) -> ProviderStatus:
    return ProviderStatus(name=p.meta.provider_name, mode=p.meta.mode, is_stub=p.meta.is_stub,
                          available=getattr(p, "available", True) is not False)


def _readiness(p) -> str:
    if getattr(p, "available", True) is False:
        return "UNAVAILABLE"
    return "STUB_READY" if p.meta.is_stub else "REAL_REGISTERED_NOT_PROBED"


@router.get("/health", response_model=HealthResponse, summary="Application health (functional)",
            description="`application_status` says the app process is up; `provider_readiness`/`real_integrations` say what is actually wired. Reports app status, contract version, execution mode and provider modes. It only "
                        "verifies that the app is running and providers are registered; it probes durable database connectivity but does not execute "
                        "model inference or inspect images (see `not_checked`).")
def health(request: Request) -> HealthResponse:
    s = request.app.state
    real = {k: ("NOT_INTEGRATED" if p.meta.is_stub else "REGISTERED_NOT_VERIFIED")
            for k, p in (("cv", s.cv), ("nlp", s.nlp), ("mismatch", s.mismatch))}
    checked = ["application process responding", "providers registered", "provider modes read from metadata"]
    not_checked = ["model weights / inference", "image storage"]
    if s.repo.durable:
        db_ok = bool(getattr(s.repo, "ping", lambda: False)())
        real["database"] = "CONNECTED" if db_ok else "UNAVAILABLE"
        checked.append("database SELECT 1 connectivity")
    else:
        real["database"] = "NOT_INTEGRATED"
        not_checked.append("database connectivity")
    return HealthResponse(
        mode=ProcessingMode.STUB if s.stub_mode else ProcessingMode.REAL, banner=s.banner,
        providers={"cv": _ps(s.cv), "nlp": _ps(s.nlp), "mismatch": _ps(s.mismatch)},
        provider_readiness={"cv": _readiness(s.cv), "nlp": _readiness(s.nlp), "mismatch": _readiness(s.mismatch)},
        real_integrations=real,
        storage=StorageInfo(kind=type(s.repo).__name__, durable=bool(s.repo.durable)),
        checks_performed=checked,
        not_checked=not_checked)
