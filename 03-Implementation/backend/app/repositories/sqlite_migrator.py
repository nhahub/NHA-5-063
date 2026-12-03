"""Versioned SQL migration runner for the SmartListing SQLite repository (Member 2).

Migration files live in ``sqlite_migrations/`` and are named ``NNNN_description.sql`` (NNNN = 0001, 0002, ...,
contiguous). Applied migrations are recorded in ``schema_migrations`` with a SHA-256 checksum.

Guarantees
  * Each migration runs at most once (re-checked inside the write transaction, so two processes
    starting together cannot both apply it).
  * Each migration is atomic: all statements + its bookkeeping row commit together, or nothing does.
  * An already-applied migration whose file later changed, or a database that contains a migration this code
    does not know (newer database / older code), is refused instead of being silently "upgraded".
  * Migrations are only ever added, never edited, so existing data is preserved.
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Union

from .interfaces import RepositoryError

DEFAULT_MIGRATIONS_DIR = Path(__file__).resolve().parent / "sqlite_migrations"
_FILENAME = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")

_BOOKKEEPING_DDL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version     INTEGER PRIMARY KEY CHECK (version >= 1),
    name        TEXT NOT NULL,
    checksum    TEXT NOT NULL,
    applied_at  TEXT NOT NULL
)
"""


class MigrationError(RepositoryError):
    """Migration problem (bad files, checksum drift, newer database, failed statement)."""


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    path: Path
    sql: str
    checksum: str


def _checksum(raw: bytes) -> str:
    # Normalise line endings so Windows/git autocrlf checkouts hash identically.
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def discover_migrations(migrations_dir: Union[str, Path, None] = None) -> list[Migration]:
    directory = Path(migrations_dir) if migrations_dir is not None else DEFAULT_MIGRATIONS_DIR
    if not directory.is_dir():
        raise MigrationError(f"migrations directory not found: {directory}")
    found: list[Migration] = []
    for path in sorted(directory.glob("*.sql")):
        m = _FILENAME.match(path.name)
        if not m:
            raise MigrationError(f"migration file name must look like 0001_name.sql: {path.name}")
        raw = path.read_bytes()
        found.append(Migration(int(m.group(1)), m.group(2), path,
                               raw.decode("utf-8").replace("\r\n", "\n"), _checksum(raw)))
    found.sort(key=lambda mig: mig.version)
    versions = [mig.version for mig in found]
    if len(versions) != len(set(versions)):
        raise MigrationError("duplicate migration version numbers")
    if versions != list(range(1, len(versions) + 1)):
        raise MigrationError(f"migration versions must be contiguous from 0001, got {versions}")
    return found


def split_statements(sql: str) -> list[str]:
    """Split a script into single statements using SQLite's own completeness check
    (handles CREATE TRIGGER ... BEGIN ...; END; correctly)."""
    statements: list[str] = []
    buffer = ""
    for line in sql.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statements.append(buffer.strip())
            buffer = ""
    leftover = "\n".join(ln for ln in buffer.splitlines() if ln.strip() and not ln.strip().startswith("--"))
    if leftover.strip():
        raise MigrationError("migration ends with an unterminated statement (missing ';')")
    return statements


def current_version(conn: sqlite3.Connection) -> int:
    """Highest applied migration version (0 if none / bookkeeping table absent)."""
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'").fetchone()
    if not exists:
        return 0
    row = conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()
    return int(row[0])


def migrate(conn: sqlite3.Connection, migrations_dir: Union[str, Path, None] = None) -> list[int]:
    """Apply all pending migrations. Returns the list of versions applied by THIS call (empty if up to date).

    ``conn`` must be in autocommit mode (``isolation_level=None``) and not inside a transaction."""
    if conn.in_transaction:
        raise MigrationError("migrate() must be called outside a transaction")
    migrations = discover_migrations(migrations_dir)
    known = {m.version: m for m in migrations}

    try:
        conn.execute(_BOOKKEEPING_DDL)
        applied = {int(r[0]): (r[1], r[2]) for r in
                   conn.execute("SELECT version, name, checksum FROM schema_migrations")}
    except sqlite3.Error as exc:
        raise MigrationError("cannot read migration bookkeeping") from exc

    for version, (name, checksum) in applied.items():
        mig = known.get(version)
        if mig is None:
            raise MigrationError(
                f"database has migration {version:04d}_{name} which this code does not know "
                f"(database is newer than the application)")
        if mig.checksum != checksum or mig.name != name:
            raise MigrationError(
                f"applied migration {version:04d}_{name} was modified after being applied; "
                f"never edit an applied migration, add a new one")

    newly_applied: list[int] = []
    for mig in migrations:
        if mig.version in applied:
            continue
        if applied and mig.version < max(applied):
            raise MigrationError(f"migration {mig.version:04d} is pending but a later one is already applied")
        try:
            conn.execute("BEGIN IMMEDIATE")
            already = conn.execute("SELECT 1 FROM schema_migrations WHERE version = ?", (mig.version,)).fetchone()
            if already:  # another process applied it while we waited for the write lock
                conn.execute("ROLLBACK")
                continue
            for statement in split_statements(mig.sql):
                conn.execute(statement)
            conn.execute(
                "INSERT INTO schema_migrations (version, name, checksum, applied_at) VALUES (?, ?, ?, ?)",
                (mig.version, mig.name, mig.checksum,
                 datetime.now(timezone.utc).isoformat(timespec="microseconds")))
            conn.execute("COMMIT")
        except MigrationError:
            _rollback(conn)
            raise
        except sqlite3.Error as exc:
            _rollback(conn)
            raise MigrationError(f"migration {mig.version:04d}_{mig.name} failed: {exc}") from exc
        newly_applied.append(mig.version)
        applied[mig.version] = (mig.name, mig.checksum)
    return newly_applied


def _rollback(conn: sqlite3.Connection) -> None:
    if conn.in_transaction:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
