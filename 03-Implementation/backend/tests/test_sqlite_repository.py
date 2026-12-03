"""Tests for Member 2's SQLite repository + migrations. Run from backend/:  python -m pytest tests/test_sqlite_repository.py -v
Uses only temporary databases and the shared Pydantic models / Protocol as-is."""
from __future__ import annotations

import shutil
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.enums import (
    AttributeName, DecisionChoice, InconsistencyLevel, MismatchStatus, ProcessingMode,
    ReviewState, Severity, SuggestionStatus,
)
from app.repositories.interfaces import (
    DecisionConflictError, ListingNotFoundError, ListingRecord, ListingRepository, RepositoryError,
)
from app.repositories.sqlite_migrator import (
    DEFAULT_MIGRATIONS_DIR, MigrationError, discover_migrations, migrate, split_statements,
)
from app.repositories.sqlite_repository import (
    RepositoryStorageError, SqliteRepository, SuggestionConflictError, SuggestionNotFoundError, make_repo,
)
from app.schemas import (
    ListingAssessment, ListingInput, MismatchFinding, MismatchReport, ProviderMeta, SellerDecision, SuggestedFix,
)

T0 = datetime(2026, 11, 20, 10, 0, 0, tzinfo=timezone.utc)
EXPECTED_TABLES = {
    "schema_migrations", "listings", "assessments", "assessment_findings", "assessment_evidence_flags",
    "suggested_fixes", "assessment_suggested_fixes", "seller_decisions", "review_reassessments",
}


# ---- factories (valid per the shared validators) -------------------------------------------------
def mk_listing(lid="L1", **kw) -> ListingInput:
    base = dict(listing_id=lid, product_id=f"P-{lid}", image_path_or_upload_ref=f"uploads/{lid}.jpg",
                seller_title="Blue cotton shirt", seller_description="Soft, regular fit", seller_category="Apparel")
    base.update(kw)
    return ListingInput(**base)


def mk_assessment(lid="L1", state=ReviewState.NEEDS_REVIEW, at=T0, *, meta=True, flags=("LOW_BRIGHTNESS", "BLURRY"),
                  confidence=0.87) -> ListingAssessment:
    if state == ReviewState.READY:
        findings = [
            MismatchFinding(name=AttributeName.PRODUCT_TYPE, status=MismatchStatus.MATCH, reason_code="TYPE_MATCH",
                            severity=Severity.NONE, confidence=confidence, image_value="shirt", text_value="shirt"),
            MismatchFinding(name=AttributeName.COLOR, status=MismatchStatus.MISSING, reason_code="TEXT_CLAIM_ABSENT",
                            severity=Severity.NONE, image_value="blue"),
        ]
        sev, lvl, flags = Severity.NONE, InconsistencyLevel.NONE, ()
    else:
        findings = [
            MismatchFinding(name=AttributeName.PRODUCT_TYPE, status=MismatchStatus.MISMATCH,
                            reason_code="TYPE_CONFLICT", severity=Severity.MAJOR, confidence=confidence,
                            image_value="dress", text_value="shirt"),
            MismatchFinding(name=AttributeName.COLOR, status=MismatchStatus.UNDETERMINED,
                            reason_code="LOW_CONFIDENCE", severity=Severity.UNKNOWN),
        ]
        sev, lvl = Severity.MAJOR, InconsistencyLevel.SINGLE_ATTRIBUTE
    pm = ProviderMeta(provider_name="rules-v1", mode=ProcessingMode.REAL, is_stub=False, note="unit") if meta else None
    return ListingAssessment(
        listing_id=lid, mismatch_report=MismatchReport(listing_id=lid, attributes=findings, rule_version="r1",
                                                       provider_meta=pm),
        overall_severity=sev, inconsistency_level=lvl, review_state=state, evidence_flags=list(flags),
        assessed_at=at, mode=ProcessingMode.REAL)


def mk_fix(sid="S1", lid="L1", proposed="Blue cotton dress", **kw) -> SuggestedFix:
    base = dict(suggestion_id=sid, listing_id=lid, field=AttributeName.PRODUCT_TYPE, original_text="Blue cotton shirt",
                proposed_text=proposed, reason_code="TYPE_CONFLICT", template_id="TPL-TYPE-1")
    base.update(kw)
    return SuggestedFix(**base)


def mk_decision(did="D1", lid="L1", sid="S1", choice=DecisionChoice.ACCEPT, at=T0, edited=None) -> SellerDecision:
    return SellerDecision(decision_id=did, listing_id=lid, suggestion_id=sid, choice=choice, edited_text=edited,
                          decided_at=at)


@pytest.fixture
def db_path(tmp_path) -> Path:
    return tmp_path / "sub" / "smartlisting.db"  # also proves the parent directory is created


@pytest.fixture
def repo(db_path):
    r = SqliteRepository(db_path)
    yield r
    r.close()


@pytest.fixture
def seeded(repo):
    repo.save_listing(mk_listing("L1"))
    repo.save_assessment(mk_assessment("L1"), [mk_fix("S1"), mk_fix("S2", field=AttributeName.COLOR,
                                                                      original_text="blue", proposed_text="navy",
                                                                      reason_code="COLOR_CONFLICT")])
    return repo


def raw(path: Path) -> sqlite3.Connection:
    c = sqlite3.connect(path)
    c.execute("PRAGMA foreign_keys = ON")
    return c


# ================================================================================================
# 1. Initialisation, schema, migrations
# ================================================================================================
class TestInitAndSchema:
    def test_initialisation_creates_database_file_and_tables(self, db_path):
        assert not db_path.exists()
        with SqliteRepository(db_path) as r:
            assert r.schema_version() == 2
        assert db_path.exists()
        c = raw(db_path)
        tables = {t[0] for t in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        c.close()
        assert tables == EXPECTED_TABLES

    def test_expected_indexes_and_triggers_exist(self, db_path):
        SqliteRepository(db_path).close()
        c = raw(db_path)
        idx = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='index'")}
        trg = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
        c.close()
        assert {"ux_assessments_current", "ix_assessments_queue", "ix_seller_decisions_listing",
                "ix_suggested_fixes_listing"} <= idx
        assert {"trg_seller_decisions_no_update", "trg_seller_decisions_no_delete"} <= trg

    def test_column_names_match_shared_schemas(self, db_path):
        SqliteRepository(db_path).close()
        c = raw(db_path)
        cols = lambda t: {r[1] for r in c.execute(f"PRAGMA table_info({t})")}
        assert {"listing_id", "product_id", "image_path_or_upload_ref", "seller_title", "seller_description",
                "seller_category"} <= cols("listings")
        assert set(ListingInput.model_fields) <= cols("listings")
        assert set(SuggestedFix.model_fields) <= cols("suggested_fixes")
        assert set(SellerDecision.model_fields) <= cols("seller_decisions")
        assert set(MismatchFinding.model_fields) <= cols("assessment_findings")
        assert {"overall_severity", "inconsistency_level", "review_state", "assessed_at", "mode"} <= cols("assessments")
        c.close()

    def test_foreign_keys_pragma_enabled(self, repo):
        assert repo._conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1

    def test_wal_for_file_db(self, repo):
        assert repo._conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"


class TestMigrations:
    def test_migration_recorded_with_checksum(self, db_path):
        SqliteRepository(db_path).close()
        c = raw(db_path)
        rows = c.execute("SELECT version, name, checksum, applied_at FROM schema_migrations").fetchall()
        c.close()
        assert len(rows) == 2 and rows[0][0] == 1 and rows[0][1] == "initial"
        assert rows[1][0] == 2 and rows[1][1] == "review_lifecycle"
        assert len(rows[0][2]) == 64 and rows[0][3]

    def test_running_migrations_more_than_once_is_a_noop(self, db_path):
        SqliteRepository(db_path).close()
        c = raw(db_path)
        first = c.execute("SELECT applied_at FROM schema_migrations").fetchall()
        c.close()
        for _ in range(3):
            SqliteRepository(db_path).close()
        c = raw(db_path)
        again = c.execute("SELECT applied_at FROM schema_migrations").fetchall()
        c.close()
        assert first == again and len(again) == 2

    def test_explicit_migrate_returns_applied_versions(self, db_path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(db_path, isolation_level=None)
        assert migrate(conn) == [1, 2]
        assert migrate(conn) == []
        conn.close()

    def test_auto_migrate_false_then_manual(self, db_path):
        r = SqliteRepository(db_path, auto_migrate=False)
        assert r.schema_version() == 0
        assert r.migrate() == [1, 2]
        assert r.schema_version() == 2
        r.close()

    def test_upgrade_preserves_existing_data(self, tmp_path, db_path):
        mdir = tmp_path / "mig"
        mdir.mkdir()
        shutil.copy(DEFAULT_MIGRATIONS_DIR / "0001_initial.sql", mdir / "0001_initial.sql")
        r = SqliteRepository(db_path, migrations_dir=mdir)
        r.save_listing(mk_listing("L1"))
        r.save_assessment(mk_assessment("L1"), [mk_fix("S1")])
        r.save_seller_decision(mk_decision())
        r.close()
        (mdir / "0002_listing_notes.sql").write_text("ALTER TABLE listings ADD COLUMN internal_note TEXT;\n")
        r2 = SqliteRepository(db_path, migrations_dir=mdir)
        assert r2.schema_version() == 2
        assert r2.get_listing("L1").listing == mk_listing("L1")
        assert r2.get_listing("L1").suggested_fixes == [mk_fix("S1")]
        assert len(r2.get_seller_decisions("L1")) == 1
        r2.close()

    def test_edited_applied_migration_is_rejected(self, tmp_path, db_path):
        mdir = tmp_path / "mig"
        shutil.copytree(DEFAULT_MIGRATIONS_DIR, mdir)
        SqliteRepository(db_path, migrations_dir=mdir).close()
        with open(mdir / "0001_initial.sql", "a") as fh:
            fh.write("\n-- sneaky edit\n")
        with pytest.raises(MigrationError):
            SqliteRepository(db_path, migrations_dir=mdir)

    def test_crlf_checkout_does_not_change_checksum(self, tmp_path, db_path):
        mdir = tmp_path / "mig"
        shutil.copytree(DEFAULT_MIGRATIONS_DIR, mdir)
        SqliteRepository(db_path, migrations_dir=mdir).close()
        p = mdir / "0001_initial.sql"
        p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
        SqliteRepository(db_path, migrations_dir=mdir).close()  # must not raise

    def test_database_newer_than_code_is_rejected(self, tmp_path, db_path):
        mdir = tmp_path / "mig"
        shutil.copytree(DEFAULT_MIGRATIONS_DIR, mdir)
        (mdir / "0003_extra.sql").write_text("ALTER TABLE listings ADD COLUMN x TEXT;\n")
        SqliteRepository(db_path, migrations_dir=mdir).close()
        with pytest.raises(MigrationError):
            SqliteRepository(db_path)  # default dir only knows 0001 and 0002

    def test_failed_migration_rolls_back_completely(self, tmp_path, db_path):
        mdir = tmp_path / "mig"
        shutil.copytree(DEFAULT_MIGRATIONS_DIR, mdir)
        SqliteRepository(db_path, migrations_dir=mdir).close()
        (mdir / "0003_bad.sql").write_text("CREATE TABLE half_done (a INTEGER);\nINSERT INTO nonexistent VALUES (1);\n")
        with pytest.raises(MigrationError):
            SqliteRepository(db_path, migrations_dir=mdir)
        c = raw(db_path)
        assert c.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] == 2
        assert not c.execute("SELECT 1 FROM sqlite_master WHERE name='half_done'").fetchone()
        c.close()

    def test_bad_migration_files_rejected(self, tmp_path):
        d = tmp_path / "m"
        d.mkdir()
        (d / "0001_a.sql").write_text("SELECT 1;")
        (d / "0003_c.sql").write_text("SELECT 1;")
        with pytest.raises(MigrationError):
            discover_migrations(d)  # gap
        (d / "0003_c.sql").unlink()
        (d / "oops.sql").write_text("SELECT 1;")
        with pytest.raises(MigrationError):
            discover_migrations(d)  # bad name
        with pytest.raises(MigrationError):
            discover_migrations(tmp_path / "missing")

    def test_unterminated_statement_rejected(self):
        with pytest.raises(MigrationError):
            split_statements("CREATE TABLE a (x INTEGER)")

    def test_trigger_statements_split_correctly(self):
        stmts = split_statements(
            "CREATE TABLE a (x);\nCREATE TRIGGER t BEFORE DELETE ON a BEGIN SELECT RAISE(ABORT,'x'); END;\n-- tail\n")
        assert len(stmts) == 2

    def test_concurrent_startup_applies_once(self, db_path):
        errors = []

        def start():
            try:
                SqliteRepository(db_path).close()
            except Exception as exc:  # pragma: no cover
                errors.append(exc)

        threads = [threading.Thread(target=start) for _ in range(6)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        assert not errors
        c = raw(db_path)
        assert c.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == 2
        c.close()


# ================================================================================================
# 2. Entity round-trips
# ================================================================================================
class TestListings:
    def test_roundtrip_full_and_minimal(self, repo):
        full = mk_listing("L1")
        minimal = mk_listing("L2", seller_description=None, seller_category=None)
        repo.save_listing(full)
        repo.save_listing(minimal)
        a, b = repo.get_listing("L1"), repo.get_listing("L2")
        assert isinstance(a, ListingRecord) and a.listing == full
        assert b.listing == minimal and b.listing.seller_description is None
        assert a.assessment is None and a.suggested_fixes == []

    def test_unicode_arabic_roundtrip(self, repo):
        l = mk_listing("L1", seller_title="قميص قطني أزرق", seller_description="ناعم ومريح")
        repo.save_listing(l)
        assert repo.get_listing("L1").listing == l

    def test_upsert_replaces_content_and_keeps_created_at(self, repo, db_path):
        repo.save_listing(mk_listing("L1"))
        c = raw(db_path)
        created = c.execute("SELECT created_at FROM listings").fetchone()[0]
        repo.save_listing(mk_listing("L1", seller_title="Updated title", seller_description=None))
        row = c.execute("SELECT seller_title, created_at, updated_at FROM listings").fetchone()
        assert c.execute("SELECT COUNT(*) FROM listings").fetchone()[0] == 1
        c.close()
        assert row[0] == "Updated title" and row[1] == created and row[2] >= created
        assert repo.get_listing("L1").listing.seller_description is None

    def test_missing_returns_none_not_raise(self, repo):
        assert repo.get_listing("nope") is None
        assert repo.get_assessment("nope") is None
        assert repo.get_seller_decisions("nope") == []
        assert repo.get_assessment_history("nope") == []
        assert repo.get_suggested_fix("nope") is None
        assert repo.get_suggested_fixes("nope") == []
        assert repo.get_seller_decision("nope") is None
        assert repo.get_seller_decisions_for_suggestion("nope") == []

    def test_sql_injection_like_ids_are_inert(self, repo):
        repo.save_listing(mk_listing("L1"))
        assert repo.get_listing("L1' OR '1'='1") is None
        assert repo.get_listing("L1; DROP TABLE listings;--") is None
        assert repo.get_listing("L1") is not None


class TestAssessments:
    def test_roundtrip_with_and_without_provider_meta(self, repo):
        repo.save_listing(mk_listing("L1"))
        repo.save_listing(mk_listing("L2"))
        a1, a2 = mk_assessment("L1", meta=True), mk_assessment("L2", meta=False, flags=(), confidence=None)
        repo.save_assessment(a1)
        repo.save_assessment(a2)
        assert repo.get_assessment("L1") == a1
        assert repo.get_assessment("L2") == a2
        assert repo.get_assessment("L2").mismatch_report.provider_meta is None

    def test_order_of_findings_and_flags_preserved(self, repo):
        repo.save_listing(mk_listing("L1"))
        a = mk_assessment("L1", flags=("ZED_FLAG", "ALPHA_FLAG", "MID_FLAG"))
        repo.save_assessment(a)
        got = repo.get_assessment("L1")
        assert got.evidence_flags == ["ZED_FLAG", "ALPHA_FLAG", "MID_FLAG"]
        assert [f.name for f in got.mismatch_report.attributes] == [AttributeName.PRODUCT_TYPE, AttributeName.COLOR]

    def test_timezone_normalised_to_utc_same_instant(self, repo):
        repo.save_listing(mk_listing("L1"))
        cairo = timezone(timedelta(hours=2))
        a = mk_assessment("L1", at=datetime(2026, 11, 20, 12, 30, tzinfo=cairo))
        repo.save_assessment(a)
        got = repo.get_assessment("L1")
        assert got.assessed_at == a.assessed_at and got.assessed_at.utcoffset() == timedelta(0)
        assert got.assessed_at.tzinfo is not None

    def test_ready_assessment_roundtrip(self, repo):
        repo.save_listing(mk_listing("L1"))
        a = mk_assessment("L1", ReviewState.READY)
        repo.save_assessment(a)
        assert repo.get_assessment("L1") == a

    def test_unknown_listing_raises_and_writes_nothing(self, repo, db_path):
        with pytest.raises(ListingNotFoundError) as ei:
            repo.save_assessment(mk_assessment("ghost"), [mk_fix("S1", "ghost")])
        assert isinstance(ei.value, RepositoryError) and isinstance(ei.value, KeyError)
        c = raw(db_path)
        assert c.execute("SELECT COUNT(*) FROM assessments").fetchone()[0] == 0
        assert c.execute("SELECT COUNT(*) FROM suggested_fixes").fetchone()[0] == 0
        c.close()

    def test_replacement_keeps_history_and_latest_wins(self, repo):
        repo.save_listing(mk_listing("L1"))
        a1 = mk_assessment("L1", ReviewState.NEEDS_REVIEW, at=T0)
        a2 = mk_assessment("L1", ReviewState.HIGH_PRIORITY, at=T0 + timedelta(hours=1))
        repo.save_assessment(a1)
        repo.save_assessment(a2)
        assert repo.get_assessment("L1") == a2
        assert repo.get_listing("L1").assessment == a2
        assert repo.get_assessment_history("L1") == [a1, a2]

    def test_identical_resubmit_does_not_create_new_version(self, repo):
        repo.save_listing(mk_listing("L1"))
        a = mk_assessment("L1")
        for _ in range(3):
            repo.save_assessment(a, [mk_fix("S1")])
        assert len(repo.get_assessment_history("L1")) == 1

    def test_same_assessment_with_different_fixes_is_a_new_version(self, repo):
        repo.save_listing(mk_listing("L1"))
        a = mk_assessment("L1")
        repo.save_assessment(a, [mk_fix("S1")])
        repo.save_assessment(a, [mk_fix("S1"), mk_fix("S9", proposed="Blue dress")])
        assert len(repo.get_assessment_history("L1")) == 2

    def test_history_rows_are_immutable(self, seeded, db_path):
        c = raw(db_path)
        with pytest.raises(sqlite3.DatabaseError):
            c.execute("UPDATE assessments SET review_state = 'READY'")
        with pytest.raises(sqlite3.DatabaseError):
            c.execute("DELETE FROM assessments")
        with pytest.raises(sqlite3.DatabaseError):
            c.execute("UPDATE assessment_findings SET severity = 'NONE'")
        with pytest.raises(sqlite3.DatabaseError):
            c.execute("DELETE FROM assessment_evidence_flags")
        c.close()


class TestSuggestedFixes:
    def test_roundtrip_via_assessment_and_by_id(self, seeded):
        fixes = seeded.get_listing("L1").suggested_fixes
        assert [f.suggestion_id for f in fixes] == ["S1", "S2"]
        assert fixes[0] == mk_fix("S1")
        assert fixes[0].status == SuggestionStatus.PROPOSED
        assert seeded.get_suggested_fix("S2").field == AttributeName.COLOR
        assert seeded.get_suggested_fixes("L1") == fixes

    def test_fix_order_is_preserved(self, repo):
        repo.save_listing(mk_listing("L1"))
        repo.save_assessment(mk_assessment("L1"), [mk_fix("Z9"), mk_fix("A1", proposed="x1"), mk_fix("M5", proposed="x2")])
        assert [f.suggestion_id for f in repo.get_listing("L1").suggested_fixes] == ["Z9", "A1", "M5"]

    def test_replacement_assessment_swaps_current_fixes_but_history_remains(self, seeded):
        seeded.save_assessment(mk_assessment("L1", at=T0 + timedelta(minutes=5)), [mk_fix("S3", proposed="Another")])
        assert [f.suggestion_id for f in seeded.get_listing("L1").suggested_fixes] == ["S3"]
        assert [f.suggestion_id for f in seeded.get_suggested_fixes("L1", current_only=False)] == ["S1", "S2", "S3"]
        assert seeded.get_suggested_fix("S1") is not None

    def test_atomic_assessment_and_fixes_on_failure(self, repo, db_path):
        repo.save_listing(mk_listing("L1"))
        repo.save_listing(mk_listing("L2"))
        repo.save_assessment(mk_assessment("L2"), [mk_fix("OWNED", "L2")])
        with pytest.raises(SuggestionConflictError):  # second fix steals another listing's id -> whole save rolls back
            repo.save_assessment(mk_assessment("L1"), [mk_fix("S1"), mk_fix("OWNED", "L1")])
        assert repo.get_assessment("L1") is None
        assert repo.get_suggested_fix("S1") is None

    def test_invalid_fix_arguments(self, repo):
        repo.save_listing(mk_listing("L1"))
        with pytest.raises(ValueError):
            repo.save_assessment(mk_assessment("L1"), [mk_fix("S1"), mk_fix("S1")])
        with pytest.raises(ValueError):
            repo.save_assessment(mk_assessment("L1"), [mk_fix("S1", "OTHER")])
        assert repo.get_assessment("L1") is None

    def test_resaving_same_fix_id_with_new_content_allowed_before_any_decision(self, repo):
        repo.save_listing(mk_listing("L1"))
        repo.save_assessment(mk_assessment("L1"), [mk_fix("S1", proposed="v1")])
        repo.save_assessment(mk_assessment("L1", at=T0 + timedelta(hours=1)), [mk_fix("S1", proposed="v2")])
        assert repo.get_suggested_fix("S1").proposed_text == "v2"

    def test_changing_a_decided_fix_is_refused(self, seeded):
        seeded.save_seller_decision(mk_decision())
        with pytest.raises(SuggestionConflictError):
            seeded.save_assessment(mk_assessment("L1", at=T0 + timedelta(hours=1)), [mk_fix("S1", proposed="changed")])
        assert seeded.get_suggested_fix("S1").proposed_text == "Blue cotton dress"
        assert len(seeded.get_assessment_history("L1")) == 1  # rolled back

    def test_decided_fix_unchanged_can_be_relinked(self, seeded):
        seeded.save_seller_decision(mk_decision())
        seeded.save_assessment(mk_assessment("L1", at=T0 + timedelta(hours=1)), [mk_fix("S1")])
        assert [f.suggestion_id for f in seeded.get_listing("L1").suggested_fixes] == ["S1"]


class TestSellerDecisions:
    def test_roundtrip_accept_edit_ignore(self, seeded):
        d1 = mk_decision("D1", sid="S1", choice=DecisionChoice.ACCEPT, at=T0)
        d2 = mk_decision("D2", sid="S2", choice=DecisionChoice.EDIT, at=T0 + timedelta(seconds=1), edited="Navy blue")
        d3 = mk_decision("D3", sid="S1", choice=DecisionChoice.IGNORE, at=T0 + timedelta(seconds=2))
        for d in (d1, d2, d3):
            seeded.save_seller_decision(d)
        assert seeded.get_seller_decisions("L1") == [d1, d2, d3]
        assert seeded.get_seller_decision("D2") == d2
        assert seeded.get_seller_decisions_for_suggestion("S1") == [d1, d3]

    def test_unknown_listing(self, seeded):
        with pytest.raises(ListingNotFoundError):
            seeded.save_seller_decision(mk_decision(lid="ghost"))

    def test_unknown_suggestion_or_wrong_listing(self, seeded):
        seeded.save_listing(mk_listing("L2"))
        with pytest.raises(SuggestionNotFoundError):
            seeded.save_seller_decision(mk_decision(sid="nope"))
        with pytest.raises(SuggestionNotFoundError):
            seeded.save_seller_decision(mk_decision(lid="L2", sid="S1"))  # S1 belongs to L1
        assert seeded.get_seller_decisions("L1") == [] and seeded.get_seller_decisions("L2") == []

    def test_identical_resubmit_is_noop(self, seeded, db_path):
        d = mk_decision()
        seeded.save_seller_decision(d)
        seeded.save_seller_decision(d)
        seeded.save_seller_decision(mk_decision(at=T0.astimezone(timezone(timedelta(hours=3)))))  # same instant
        assert seeded.get_seller_decisions("L1") == [d]
        c = raw(db_path)
        assert c.execute("SELECT COUNT(*) FROM seller_decisions").fetchone()[0] == 1
        c.close()

    def test_same_id_different_content_conflicts_and_original_kept(self, seeded):
        seeded.save_seller_decision(mk_decision(choice=DecisionChoice.ACCEPT))
        with pytest.raises(DecisionConflictError):
            seeded.save_seller_decision(mk_decision(choice=DecisionChoice.IGNORE))
        with pytest.raises(DecisionConflictError):
            seeded.save_seller_decision(mk_decision(at=T0 + timedelta(days=1)))
        assert seeded.get_seller_decisions("L1")[0].choice == DecisionChoice.ACCEPT

    def test_order_by_decided_at_then_insertion(self, seeded):
        late = mk_decision("D-late", at=T0 + timedelta(minutes=5))
        tie_a = mk_decision("D-zzz", at=T0)
        tie_b = mk_decision("D-aaa", at=T0)  # inserted after tie_a, id sorts earlier: insertion order must win
        for d in (late, tie_a, tie_b):
            seeded.save_seller_decision(d)
        assert [d.decision_id for d in seeded.get_seller_decisions("L1")] == ["D-zzz", "D-aaa", "D-late"]

    def test_decisions_are_append_only_at_db_level(self, seeded, db_path):
        seeded.save_seller_decision(mk_decision())
        c = raw(db_path)
        with pytest.raises(sqlite3.DatabaseError):
            c.execute("UPDATE seller_decisions SET choice = 'IGNORE'")
        with pytest.raises(sqlite3.DatabaseError):
            c.execute("DELETE FROM seller_decisions")
        c.close()

    def test_does_not_alter_suggestion_status(self, seeded):
        seeded.save_seller_decision(mk_decision())
        assert seeded.get_suggested_fix("S1").status == SuggestionStatus.PROPOSED  # documented open item


# ================================================================================================
# 3. Foreign keys & relationships (raw SQL, bypassing the repository)
# ================================================================================================
class TestForeignKeys:
    def test_assessment_requires_listing(self, repo, db_path):
        c = raw(db_path)
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("""INSERT INTO assessments (listing_id, version, overall_severity, inconsistency_level,
                         review_state, assessed_at, mode, report_rule_version, recorded_at)
                         VALUES ('ghost', 1, 'NONE', 'NONE', 'READY', 'x', 'REAL', 'r', 'x')""")
        c.close()

    def test_suggested_fix_requires_listing(self, repo, db_path):
        c = raw(db_path)
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("""INSERT INTO suggested_fixes (suggestion_id, listing_id, field, original_text, proposed_text,
                         reason_code, template_id, status, created_at, updated_at)
                         VALUES ('S', 'ghost', 'COLOR', 'a', 'b', 'C', 'T', 'PROPOSED', 'x', 'x')""")
        c.close()

    def test_decision_requires_matching_listing_suggestion_pair(self, seeded, db_path):
        seeded.save_listing(mk_listing("L2"))
        c = raw(db_path)
        with pytest.raises(sqlite3.IntegrityError):  # S1 exists but belongs to L1, not L2
            c.execute("""INSERT INTO seller_decisions (decision_id, listing_id, suggestion_id, choice, decided_at,
                         recorded_at) VALUES ('X', 'L2', 'S1', 'ACCEPT', 'x', 'x')""")
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("""INSERT INTO seller_decisions (decision_id, listing_id, suggestion_id, choice, decided_at,
                         recorded_at) VALUES ('X', 'L1', 'nope', 'ACCEPT', 'x', 'x')""")
        c.close()

    def test_listing_with_history_cannot_be_deleted(self, seeded, db_path):
        c = raw(db_path)
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("DELETE FROM listings WHERE listing_id = 'L1'")
        c.close()

    def test_only_one_current_assessment_per_listing(self, seeded, db_path):
        c = raw(db_path)
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("""INSERT INTO assessments (listing_id, version, is_current, overall_severity, inconsistency_level,
                         review_state, assessed_at, mode, report_rule_version, recorded_at)
                         VALUES ('L1', 99, 1, 'NONE', 'NONE', 'READY', 'x', 'REAL', 'r', 'x')""")
        c.close()

    def test_confidence_range_and_duplicate_attribute_constraints(self, seeded, db_path):
        c = raw(db_path)
        aid = c.execute("SELECT assessment_id FROM assessments").fetchone()[0]
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("""INSERT INTO assessment_findings (assessment_id, position, name, status, reason_code, severity,
                         confidence) VALUES (?, 9, 'NEW', 'MATCH', 'X', 'NONE', 1.5)""", (aid,))
        with pytest.raises(sqlite3.IntegrityError):  # duplicate attribute name in one report
            c.execute("""INSERT INTO assessment_findings (assessment_id, position, name, status, reason_code, severity)
                         VALUES (?, 9, 'COLOR', 'MATCH', 'X', 'NONE')""", (aid,))
        c.close()

    def test_relationships_reachable_by_listing_id(self, seeded, db_path):
        seeded.save_seller_decision(mk_decision())
        c = raw(db_path)
        n = c.execute("""SELECT COUNT(*) FROM listings l JOIN assessments a ON a.listing_id = l.listing_id
                         JOIN assessment_suggested_fixes x ON x.assessment_id = a.assessment_id
                         JOIN suggested_fixes f ON f.suggestion_id = x.suggestion_id
                         JOIN seller_decisions d ON d.suggestion_id = f.suggestion_id AND d.listing_id = l.listing_id
                         WHERE l.listing_id = 'L1'""").fetchone()[0]
        c.close()
        assert n == 1


# ================================================================================================
# 4. Review queue
# ================================================================================================
class TestReviewQueue:
    @pytest.fixture
    def queue(self, repo):
        spec = [  # (id, state, minutes)
            ("L-c", ReviewState.NEEDS_REVIEW, 10), ("L-a", ReviewState.NEEDS_REVIEW, 10),
            ("L-b", ReviewState.NEEDS_REVIEW, 5), ("L-h2", ReviewState.HIGH_PRIORITY, 30),
            ("L-h1", ReviewState.HIGH_PRIORITY, 20), ("L-ready", ReviewState.READY, 1),
        ]
        for lid, st, m in spec:
            repo.save_listing(mk_listing(lid))
            repo.save_assessment(mk_assessment(lid, st, at=T0 + timedelta(minutes=m)), [mk_fix("S-" + lid, lid)])
        repo.save_listing(mk_listing("L-unassessed"))
        return repo

    def test_excludes_ready_and_unassessed_and_orders_correctly(self, queue):
        ids = [r.listing.listing_id for r in queue.list_review_queue()]
        assert ids == ["L-h1", "L-h2", "L-b", "L-a", "L-c"]

    def test_records_are_complete(self, queue):
        rec = queue.list_review_queue()[0]
        assert rec.assessment is not None and [f.suggestion_id for f in rec.suggested_fixes] == ["S-L-h1"]

    def test_state_filter(self, queue):
        assert [r.listing.listing_id for r in queue.list_review_queue(ReviewState.HIGH_PRIORITY)] == ["L-h1", "L-h2"]
        assert [r.listing.listing_id for r in queue.list_review_queue(ReviewState.NEEDS_REVIEW)] == ["L-b", "L-a", "L-c"]
        assert queue.list_review_queue(ReviewState.READY) == []

    def test_paging(self, queue):
        assert [r.listing.listing_id for r in queue.list_review_queue(limit=2)] == ["L-h1", "L-h2"]
        assert [r.listing.listing_id for r in queue.list_review_queue(limit=2, offset=2)] == ["L-b", "L-a"]
        assert [r.listing.listing_id for r in queue.list_review_queue(limit=2, offset=4)] == ["L-c"]
        assert queue.list_review_queue(limit=2, offset=99) == []

    @pytest.mark.parametrize("limit,offset", [(0, 0), (201, 0), (-1, 0), (1, -1), (True, 0), (1.5, 0), (None, 0)])
    def test_invalid_paging_raises_value_error(self, queue, limit, offset):
        with pytest.raises(ValueError):
            queue.list_review_queue(limit=limit, offset=offset)

    def test_limit_boundaries_accepted(self, queue):
        assert len(queue.list_review_queue(limit=1)) == 1
        assert len(queue.list_review_queue(limit=200)) == 5

    def test_invalid_state_raises_value_error(self, queue):
        with pytest.raises(ValueError):
            queue.list_review_queue(state="BOGUS")

    def test_reassessment_moves_listing_in_queue(self, queue):
        queue.save_assessment(mk_assessment("L-c", ReviewState.READY, at=T0 + timedelta(hours=2)))
        assert "L-c" not in [r.listing.listing_id for r in queue.list_review_queue()]

    def test_queue_uses_index_not_full_scan(self, queue):
        plan = queue._conn.execute(
            "EXPLAIN QUERY PLAN SELECT listing_id FROM assessments WHERE is_current = 1 AND review_state <> 'READY' "
            "ORDER BY review_state, assessed_at, listing_id").fetchall()
        assert any("ix_assessments_queue" in str(tuple(r)) for r in plan)


# ================================================================================================
# 5. Persistence, round-trip, compatibility, failure behaviour
# ================================================================================================
class TestPersistenceAndRoundtrip:
    def test_everything_survives_close_and_reopen(self, db_path):
        r = SqliteRepository(db_path)
        listing = mk_listing("L1")
        a1, a2 = mk_assessment("L1", at=T0), mk_assessment("L1", ReviewState.HIGH_PRIORITY, at=T0 + timedelta(hours=1))
        fixes = [mk_fix("S1"), mk_fix("S2", field=AttributeName.COLOR, original_text="blue", proposed_text="navy",
                                      reason_code="COLOR_CONFLICT")]
        d1, d2 = mk_decision("D1", sid="S1"), mk_decision("D2", sid="S2", choice=DecisionChoice.EDIT,
                                                         at=T0 + timedelta(seconds=9), edited="Navy")
        r.save_listing(listing)
        r.save_assessment(a1)
        r.save_assessment(a2, fixes)
        r.save_seller_decision(d1)
        r.save_seller_decision(d2)
        r.close()

        r2 = SqliteRepository(db_path)
        rec = r2.get_listing("L1")
        assert rec == ListingRecord(listing=listing, assessment=a2, suggested_fixes=fixes)
        assert r2.get_assessment_history("L1") == [a1, a2]
        assert r2.get_seller_decisions("L1") == [d1, d2]
        assert [x.listing.listing_id for x in r2.list_review_queue()] == ["L1"]
        r2.close()

    def test_full_roundtrip_with_every_optional_populated(self, repo):
        l = mk_listing("L1")
        a = mk_assessment("L1", confidence=0.123456789012345)
        repo.save_listing(l)
        repo.save_assessment(a, [mk_fix("S1")])
        rec = repo.get_listing("L1")
        assert rec.listing == l and rec.assessment == a
        assert rec.assessment.mismatch_report.attributes[0].confidence == 0.123456789012345  # exact float
        assert rec.model_dump() == ListingRecord(listing=l, assessment=a, suggested_fixes=[mk_fix("S1")]).model_dump()

    def test_wal_data_visible_to_second_connection_while_first_open(self, db_path):
        a, b = SqliteRepository(db_path), SqliteRepository(db_path)
        a.save_listing(mk_listing("L1"))
        assert b.get_listing("L1") is not None
        a.close()
        b.close()

    def test_threaded_writes(self, db_path):
        repo = SqliteRepository(db_path)
        errors = []

        def work(i):
            try:
                lid = f"T{i}"
                repo.save_listing(mk_listing(lid))
                repo.save_assessment(mk_assessment(lid), [mk_fix(f"S{i}", lid)])
                repo.save_seller_decision(mk_decision(f"D{i}", lid, f"S{i}"))
            except Exception as exc:  # pragma: no cover
                errors.append(exc)

        ts = [threading.Thread(target=work, args=(i,)) for i in range(20)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        assert not errors
        assert len(repo.list_review_queue(limit=200)) == 20
        repo.close()


class TestBackendCompatibility:
    def test_satisfies_runtime_checkable_protocol(self, repo):
        assert isinstance(repo, ListingRepository)

    def test_durable_flag(self, repo):
        assert repo.durable is True
        mem = make_repo()
        assert mem.durable is False and isinstance(mem, ListingRepository)
        mem.close()

    def test_method_signatures_match_protocol(self):
        import inspect
        for name in ("save_listing", "save_assessment", "get_listing", "get_assessment", "list_review_queue",
                     "save_seller_decision", "get_seller_decisions"):
            proto = list(inspect.signature(getattr(ListingRepository, name)).parameters)
            impl = list(inspect.signature(getattr(SqliteRepository, name)).parameters)
            assert proto == impl, name
        d = inspect.signature(SqliteRepository.list_review_queue).parameters
        assert d["limit"].default == 50 and d["offset"].default == 0 and d["state"].default is None

    def test_exception_hierarchy(self):
        for exc in (RepositoryStorageError, SuggestionNotFoundError, SuggestionConflictError, MigrationError,
                    ListingNotFoundError, DecisionConflictError):
            assert issubclass(exc, RepositoryError)

    def test_in_memory_repo_works_like_file_repo(self):
        with make_repo() as r:
            r.save_listing(mk_listing("L1"))
            r.save_assessment(mk_assessment("L1"), [mk_fix("S1")])
            r.save_seller_decision(mk_decision())
            assert r.get_listing("L1").suggested_fixes == [mk_fix("S1")]
            assert r.ping() is True

    def test_make_repo_returns_fresh_empty_each_call(self):
        a, b = make_repo(), make_repo()
        a.save_listing(mk_listing("L1"))
        assert b.get_listing("L1") is None
        a.close()
        b.close()

    def test_shared_contract_suite_if_available(self, tmp_path):
        """Runs the team's tests/repository_contract.py when it exists in the project (skipped here otherwise)."""
        mod = pytest.importorskip("tests.repository_contract")
        mod.run_repository_contract(lambda: SqliteRepository(str(tmp_path / "a.db")))
        mod.run_ordering_and_paging_contract(lambda: SqliteRepository(str(tmp_path / "b.db")))


class TestFailureBehaviour:
    def test_closed_repo_raises_repository_error(self, db_path):
        r = SqliteRepository(db_path)
        r.close()
        r.close()  # idempotent
        with pytest.raises(RepositoryError):
            r.get_listing("L1")
        with pytest.raises(RepositoryError):
            r.save_listing(mk_listing())
        assert r.ping() is False

    def test_corrupt_database_file_raises_repository_error_without_raw_text(self, db_path):
        db_path.parent.mkdir(parents=True)
        db_path.write_bytes(b"this is definitely not a sqlite database" * 50)
        with pytest.raises(RepositoryError) as ei:
            SqliteRepository(db_path)
        assert not isinstance(ei.value, sqlite3.Error) and "not a database" not in str(ei.value)

    def test_corrupt_stored_row_is_translated(self, seeded, db_path):
        c = raw(db_path)
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("UPDATE listings SET seller_title = ''")  # preserve CHECK constraint
        c.close()

    def test_locked_database_surfaces_as_repository_error(self, db_path):
        r = SqliteRepository(db_path, busy_timeout_ms=100)
        blocker = sqlite3.connect(db_path, isolation_level=None)
        blocker.execute("BEGIN IMMEDIATE")
        with pytest.raises(RepositoryStorageError):
            r.save_listing(mk_listing())
        blocker.execute("ROLLBACK")
        blocker.close()
        r.save_listing(mk_listing())  # recovers
        r.close()
