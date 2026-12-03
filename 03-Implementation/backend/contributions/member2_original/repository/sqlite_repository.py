"""SQLite implementation of ``ListingRepository`` (Member 2).

Implements the contract in ``interfaces.py`` exactly (signatures, ordering, error semantics) and adds
read-only history/lookup helpers. Nothing here touches schemas, enums or interfaces.

Wiring (Member 4):  app = create_app(repo=SqliteRepository("smartlisting.db"))
Contract check:     python scripts\\check_repository.py app.repositories.sqlite_repository:make_repo
"""
from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional, Sequence, Union

from pydantic import ValidationError

from ..enums import ReviewState
from ..schemas import (
    ListingAssessment, ListingInput, MismatchFinding, MismatchReport, ProviderMeta,
    SellerDecision, SuggestedFix,
)
from .interfaces import DecisionConflictError, ListingNotFoundError, ListingRecord, RepositoryError
from .sqlite_migrator import MigrationError, current_version, migrate

__all__ = [
    "SqliteRepository", "make_repo", "RepositoryStorageError", "SuggestionNotFoundError",
    "SuggestionConflictError", "MigrationError",
]

_MAX_LIMIT = 200


# ---- additional exceptions (all subclass the contract's RepositoryError) --------------------
class RepositoryStorageError(RepositoryError):
    """Any sqlite failure / corrupt stored row / closed repository. Message is generic (no raw DB text)."""


class SuggestionNotFoundError(RepositoryError, KeyError):
    """save_seller_decision() referenced a suggestion_id that does not exist for that listing_id."""


class SuggestionConflictError(RepositoryError):
    """A suggestion_id was re-used with different content after a seller decision already references it,
    or it belongs to another listing."""


# ---- helpers ---------------------------------------------------------------------------------
def _ts(dt: datetime) -> str:
    """tz-aware -> fixed-width UTC ISO text (sortable)."""
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")


def _parse_ts(text: str) -> datetime:
    return datetime.fromisoformat(text)


def _now() -> str:
    return _ts(datetime.now(timezone.utc))


def _same(a, b) -> bool:
    return a.model_dump() == b.model_dump()


def _fix_content(fix: SuggestedFix) -> tuple:
    return (fix.listing_id, fix.field.value, fix.original_text, fix.proposed_text, fix.reason_code, fix.template_id)


class SqliteRepository:
    """Durable ``ListingRepository`` backed by one SQLite connection (thread-safe via an RLock).

    ``db_path``: file path (durable, WAL) or ``":memory:"`` (non-durable; ``durable`` is then False).
    """

    durable: bool

    def __init__(self, db_path: Union[str, "os.PathLike[str]"], *, migrations_dir: Union[str, Path, None] = None,
                 auto_migrate: bool = True, busy_timeout_ms: int = 5000) -> None:
        self._lock = threading.RLock()
        self._conn: Optional[sqlite3.Connection] = None
        self._migrations_dir = migrations_dir
        path = os.fspath(db_path)
        in_memory = path in (":memory:", "")
        self.durable = not in_memory
        try:
            if not in_memory:
                Path(path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(path or ":memory:", timeout=busy_timeout_ms / 1000.0,
                                   isolation_level=None, check_same_thread=False)
            self._conn = conn
            conn.row_factory = sqlite3.Row
            conn.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)}")
            conn.execute("PRAGMA foreign_keys = ON")
            if conn.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
                raise RepositoryStorageError("SQLite build does not support foreign keys")
            if not in_memory:
                conn.execute("PRAGMA journal_mode = WAL")
            if auto_migrate:
                migrate(conn, migrations_dir)
        except sqlite3.Error as exc:
            self.close()
            raise RepositoryStorageError("cannot open storage") from exc
        except RepositoryError:
            self.close()
            raise

    # ---- lifecycle / admin -------------------------------------------------------------------
    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.close()
                finally:
                    self._conn = None

    def __enter__(self) -> "SqliteRepository":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    def migrate(self) -> list[int]:
        """Apply pending migrations (only needed when constructed with auto_migrate=False)."""
        with self._lock:
            return migrate(self._require_conn(), self._migrations_dir)

    def schema_version(self) -> int:
        with self._lock:
            try:
                return current_version(self._require_conn())
            except sqlite3.Error as exc:
                raise RepositoryStorageError("storage operation failed") from exc

    def ping(self) -> bool:
        """Cheap liveness probe for /health. Never raises."""
        try:
            with self._lock:
                self._require_conn().execute("SELECT 1").fetchone()
            return True
        except Exception:
            return False

    # ---- transaction plumbing ----------------------------------------------------------------
    def _require_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            raise RepositoryStorageError("repository is closed")
        return self._conn

    @contextmanager
    def _tx(self, *, write: bool) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = self._require_conn()
            try:
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                try:
                    yield conn
                except BaseException:
                    self._rollback(conn)
                    raise
                conn.execute("COMMIT")
            except sqlite3.Error as exc:
                self._rollback(conn)
                raise RepositoryStorageError("storage operation failed") from exc
            except ValidationError as exc:
                self._rollback(conn)
                raise RepositoryStorageError("stored data failed validation") from exc

    @staticmethod
    def _rollback(conn: sqlite3.Connection) -> None:
        if conn.in_transaction:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass

    # ---- row -> model builders ---------------------------------------------------------------
    @staticmethod
    def _listing_from_row(r: sqlite3.Row) -> ListingInput:
        return ListingInput(
            listing_id=r["listing_id"], product_id=r["product_id"],
            image_path_or_upload_ref=r["image_path_or_upload_ref"], seller_title=r["seller_title"],
            seller_description=r["seller_description"], seller_category=r["seller_category"])

    @staticmethod
    def _fix_from_row(r: sqlite3.Row) -> SuggestedFix:
        return SuggestedFix(
            suggestion_id=r["suggestion_id"], listing_id=r["listing_id"], field=r["field"],
            original_text=r["original_text"], proposed_text=r["proposed_text"],
            reason_code=r["reason_code"], template_id=r["template_id"], status=r["status"])

    @staticmethod
    def _decision_from_row(r: sqlite3.Row) -> SellerDecision:
        return SellerDecision(
            decision_id=r["decision_id"], listing_id=r["listing_id"], suggestion_id=r["suggestion_id"],
            choice=r["choice"], edited_text=r["edited_text"], decided_at=_parse_ts(r["decided_at"]))

    @staticmethod
    def _assessment_from_row(c: sqlite3.Connection, r: sqlite3.Row) -> ListingAssessment:
        aid = r["assessment_id"]
        findings = [
            MismatchFinding(name=f["name"], status=f["status"], reason_code=f["reason_code"],
                            severity=f["severity"], confidence=f["confidence"],
                            image_value=f["image_value"], text_value=f["text_value"])
            for f in c.execute("SELECT * FROM assessment_findings WHERE assessment_id = ? ORDER BY position", (aid,))
        ]
        flags = [f["flag"] for f in c.execute(
            "SELECT flag FROM assessment_evidence_flags WHERE assessment_id = ? ORDER BY position", (aid,))]
        meta = None
        if r["report_provider_name"] is not None:
            meta = ProviderMeta(provider_name=r["report_provider_name"], mode=r["report_provider_mode"],
                                is_stub=bool(r["report_provider_is_stub"]), note=r["report_provider_note"])
        report = MismatchReport(listing_id=r["listing_id"], attributes=findings,
                                rule_version=r["report_rule_version"], provider_meta=meta)
        return ListingAssessment(
            listing_id=r["listing_id"], mismatch_report=report, overall_severity=r["overall_severity"],
            inconsistency_level=r["inconsistency_level"], review_state=r["review_state"],
            evidence_flags=flags, assessed_at=_parse_ts(r["assessed_at"]), mode=r["mode"])

    @classmethod
    def _fixes_of_assessment(cls, c: sqlite3.Connection, assessment_id: int) -> list[SuggestedFix]:
        rows = c.execute(
            """SELECT f.* FROM assessment_suggested_fixes l
               JOIN suggested_fixes f ON f.suggestion_id = l.suggestion_id
               WHERE l.assessment_id = ? ORDER BY l.position""", (assessment_id,)).fetchall()
        return [cls._fix_from_row(r) for r in rows]

    @staticmethod
    def _current_row(c: sqlite3.Connection, listing_id: str) -> Optional[sqlite3.Row]:
        return c.execute("SELECT * FROM assessments WHERE listing_id = ? AND is_current = 1", (listing_id,)).fetchone()

    @classmethod
    def _record(cls, c: sqlite3.Connection, listing_id: str) -> Optional[ListingRecord]:
        lr = c.execute("SELECT * FROM listings WHERE listing_id = ?", (listing_id,)).fetchone()
        if lr is None:
            return None
        ar = cls._current_row(c, listing_id)
        assessment = cls._assessment_from_row(c, ar) if ar is not None else None
        fixes = cls._fixes_of_assessment(c, ar["assessment_id"]) if ar is not None else []
        return ListingRecord(listing=cls._listing_from_row(lr), assessment=assessment, suggested_fixes=fixes)

    # ---- ListingRepository contract ----------------------------------------------------------
    def save_listing(self, listing: ListingInput) -> None:
        now = _now()
        with self._tx(write=True) as c:
            c.execute(
                """INSERT INTO listings (listing_id, product_id, image_path_or_upload_ref, seller_title,
                                         seller_description, seller_category, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT (listing_id) DO UPDATE SET
                       product_id = excluded.product_id,
                       image_path_or_upload_ref = excluded.image_path_or_upload_ref,
                       seller_title = excluded.seller_title,
                       seller_description = excluded.seller_description,
                       seller_category = excluded.seller_category,
                       updated_at = excluded.updated_at""",
                (listing.listing_id, listing.product_id, listing.image_path_or_upload_ref, listing.seller_title,
                 listing.seller_description, listing.seller_category, now, now))

    def save_assessment(self, assessment: ListingAssessment, suggested_fixes: Sequence[SuggestedFix] = ()) -> None:
        fixes = list(suggested_fixes)
        ids = [f.suggestion_id for f in fixes]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate suggestion_id in suggested_fixes")
        for f in fixes:
            if f.listing_id != assessment.listing_id:
                raise ValueError("every suggested fix must belong to the assessment's listing_id")
        now = _now()
        lid = assessment.listing_id
        with self._tx(write=True) as c:
            if c.execute("SELECT 1 FROM listings WHERE listing_id = ?", (lid,)).fetchone() is None:
                raise ListingNotFoundError(lid)

            cur = self._current_row(c, lid)
            if cur is not None:  # identical re-submit -> no new version
                if (_same(self._assessment_from_row(c, cur), assessment)
                        and [x.model_dump() for x in self._fixes_of_assessment(c, cur["assessment_id"])]
                        == [x.model_dump() for x in fixes]):
                    return
                c.execute("UPDATE assessments SET is_current = 0 WHERE assessment_id = ?", (cur["assessment_id"],))
            version = c.execute("SELECT COALESCE(MAX(version), 0) + 1 FROM assessments WHERE listing_id = ?",
                                (lid,)).fetchone()[0]

            meta = assessment.mismatch_report.provider_meta
            aid = c.execute(
                """INSERT INTO assessments (listing_id, version, is_current, overall_severity, inconsistency_level,
                       review_state, assessed_at, mode, report_rule_version, report_provider_name,
                       report_provider_mode, report_provider_is_stub, report_provider_note, recorded_at)
                   VALUES (?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (lid, version, assessment.overall_severity.value, assessment.inconsistency_level.value,
                 assessment.review_state.value, _ts(assessment.assessed_at), assessment.mode.value,
                 assessment.mismatch_report.rule_version,
                 meta.provider_name if meta else None, meta.mode.value if meta else None,
                 int(meta.is_stub) if meta else None, meta.note if meta else None, now)).lastrowid

            for pos, f in enumerate(assessment.mismatch_report.attributes):
                c.execute(
                    """INSERT INTO assessment_findings (assessment_id, position, name, status, reason_code,
                           severity, confidence, image_value, text_value) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (aid, pos, f.name.value, f.status.value, f.reason_code, f.severity.value,
                     f.confidence, f.image_value, f.text_value))
            for pos, flag in enumerate(assessment.evidence_flags):
                c.execute("INSERT INTO assessment_evidence_flags (assessment_id, position, flag) VALUES (?, ?, ?)",
                          (aid, pos, flag))

            for pos, fix in enumerate(fixes):
                self._upsert_fix(c, fix, now)
                c.execute("INSERT INTO assessment_suggested_fixes (assessment_id, suggestion_id, position) "
                          "VALUES (?, ?, ?)", (aid, fix.suggestion_id, pos))

    @staticmethod
    def _upsert_fix(c: sqlite3.Connection, fix: SuggestedFix, now: str) -> None:
        existing = c.execute("SELECT * FROM suggested_fixes WHERE suggestion_id = ?", (fix.suggestion_id,)).fetchone()
        if existing is None:
            c.execute(
                """INSERT INTO suggested_fixes (suggestion_id, listing_id, field, original_text, proposed_text,
                       reason_code, template_id, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (fix.suggestion_id, fix.listing_id, fix.field.value, fix.original_text, fix.proposed_text,
                 fix.reason_code, fix.template_id, fix.status.value, now, now))
            return
        if existing["listing_id"] != fix.listing_id:
            raise SuggestionConflictError(f"suggestion_id {fix.suggestion_id} belongs to another listing")
        if _fix_content(SqliteRepository._fix_from_row(existing)) != _fix_content(fix):
            if c.execute("SELECT 1 FROM seller_decisions WHERE suggestion_id = ? LIMIT 1",
                         (fix.suggestion_id,)).fetchone():
                raise SuggestionConflictError(
                    f"suggestion_id {fix.suggestion_id} already has seller decisions; use a new suggestion_id")
        c.execute(
            """UPDATE suggested_fixes SET field = ?, original_text = ?, proposed_text = ?, reason_code = ?,
                   template_id = ?, status = ?, updated_at = ? WHERE suggestion_id = ?""",
            (fix.field.value, fix.original_text, fix.proposed_text, fix.reason_code, fix.template_id,
             fix.status.value, now, fix.suggestion_id))

    def get_listing(self, listing_id: str) -> Optional[ListingRecord]:
        with self._tx(write=False) as c:
            return self._record(c, listing_id)

    def get_assessment(self, listing_id: str) -> Optional[ListingAssessment]:
        with self._tx(write=False) as c:
            row = self._current_row(c, listing_id)
            return self._assessment_from_row(c, row) if row is not None else None

    def list_review_queue(self, state: Optional[ReviewState] = None, limit: int = 50,
                          offset: int = 0) -> list[ListingRecord]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= _MAX_LIMIT:
            raise ValueError(f"limit must be an integer between 1 and {_MAX_LIMIT}")
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be an integer >= 0")
        state_value = ReviewState(state).value if state is not None else None  # ValueError if invalid
        with self._tx(write=False) as c:
            ids = [r[0] for r in c.execute(
                """SELECT listing_id FROM assessments
                   WHERE is_current = 1 AND review_state <> :ready
                     AND (:state IS NULL OR review_state = :state)
                   ORDER BY CASE review_state WHEN :hp THEN 0 ELSE 1 END, assessed_at ASC, listing_id ASC
                   LIMIT :limit OFFSET :offset""",
                {"ready": ReviewState.READY.value, "state": state_value, "hp": ReviewState.HIGH_PRIORITY.value,
                 "limit": limit, "offset": offset})]
            return [rec for rec in (self._record(c, i) for i in ids) if rec is not None]

    def save_seller_decision(self, decision: SellerDecision) -> None:
        now = _now()
        with self._tx(write=True) as c:
            if c.execute("SELECT 1 FROM listings WHERE listing_id = ?", (decision.listing_id,)).fetchone() is None:
                raise ListingNotFoundError(decision.listing_id)
            existing = c.execute("SELECT * FROM seller_decisions WHERE decision_id = ?",
                                 (decision.decision_id,)).fetchone()
            if existing is not None:
                if _same(self._decision_from_row(existing), decision):
                    return  # identical re-submit: no-op
                raise DecisionConflictError(decision.decision_id)
            fix = c.execute("SELECT listing_id FROM suggested_fixes WHERE suggestion_id = ?",
                            (decision.suggestion_id,)).fetchone()
            if fix is None or fix["listing_id"] != decision.listing_id:
                raise SuggestionNotFoundError(decision.suggestion_id)
            c.execute(
                """INSERT INTO seller_decisions (decision_id, listing_id, suggestion_id, choice, edited_text,
                       decided_at, recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (decision.decision_id, decision.listing_id, decision.suggestion_id, decision.choice.value,
                 decision.edited_text, _ts(decision.decided_at), now))

    def get_seller_decisions(self, listing_id: str) -> list[SellerDecision]:
        with self._tx(write=False) as c:
            rows = c.execute("SELECT * FROM seller_decisions WHERE listing_id = ? "
                             "ORDER BY decided_at ASC, decision_seq ASC", (listing_id,)).fetchall()
            return [self._decision_from_row(r) for r in rows]

    # ---- additional read-only helpers (not part of the Protocol) -----------------------------
    def get_assessment_history(self, listing_id: str) -> list[ListingAssessment]:
        """All stored assessment versions for a listing, oldest first (the last one is the current one)."""
        with self._tx(write=False) as c:
            rows = c.execute("SELECT * FROM assessments WHERE listing_id = ? ORDER BY version ASC",
                             (listing_id,)).fetchall()
            return [self._assessment_from_row(c, r) for r in rows]

    def get_suggested_fix(self, suggestion_id: str) -> Optional[SuggestedFix]:
        with self._tx(write=False) as c:
            row = c.execute("SELECT * FROM suggested_fixes WHERE suggestion_id = ?", (suggestion_id,)).fetchone()
            return self._fix_from_row(row) if row is not None else None

    def get_suggested_fixes(self, listing_id: str, *, current_only: bool = True) -> list[SuggestedFix]:
        """Fixes of the listing's current assessment (default) or every fix ever proposed, oldest first."""
        with self._tx(write=False) as c:
            if current_only:
                cur = self._current_row(c, listing_id)
                return self._fixes_of_assessment(c, cur["assessment_id"]) if cur is not None else []
            rows = c.execute("SELECT * FROM suggested_fixes WHERE listing_id = ? ORDER BY fix_seq ASC",
                             (listing_id,)).fetchall()
            return [self._fix_from_row(r) for r in rows]

    def get_seller_decision(self, decision_id: str) -> Optional[SellerDecision]:
        with self._tx(write=False) as c:
            row = c.execute("SELECT * FROM seller_decisions WHERE decision_id = ?", (decision_id,)).fetchone()
            return self._decision_from_row(row) if row is not None else None

    def get_seller_decisions_for_suggestion(self, suggestion_id: str) -> list[SellerDecision]:
        with self._tx(write=False) as c:
            rows = c.execute("SELECT * FROM seller_decisions WHERE suggestion_id = ? "
                             "ORDER BY decided_at ASC, decision_seq ASC", (suggestion_id,)).fetchall()
            return [self._decision_from_row(r) for r in rows]


def make_repo() -> SqliteRepository:
    """Zero-arg factory returning a FRESH EMPTY in-memory repository, for scripts/check_repository.py."""
    return SqliteRepository(":memory:")
