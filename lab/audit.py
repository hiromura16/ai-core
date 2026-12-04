"""Store query-free lab audit events in a private SQLite database."""

from contextlib import closing, contextmanager
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
from time import perf_counter

from lab.tracing import trace_event


OPERATIONS = {"duckdb.summary", "duckdb.search", "mcp.summary", "mcp.search", "llm.embed", "llm.answer"}
MODELS = {"foundation-chat", "foundation-embeddings"}


def _path() -> Path:
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state").expanduser()
    directory = state / "ai_core_lab"
    legacy = state / "foundation-ai-lab"
    if legacy.exists() or legacy.is_symlink():
        if directory.exists() or directory.is_symlink():
            raise RuntimeError("Two lab audit directories exist; preserve and reconcile them before proceeding.")
        directory = legacy
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.is_symlink() or directory.stat().st_mode & 0o077:
        raise RuntimeError("The lab audit directory must be private.")
    path = directory / "audit.sqlite3"
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "rb") as file:
        if os.fstat(file.fileno()).st_mode & 0o077:
            raise RuntimeError("The lab audit file must be private.")
    return path


@contextmanager
def _open_audit():
    with closing(sqlite3.connect(_path(), timeout=10)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY, occurred_at TEXT NOT NULL, operation TEXT NOT NULL,
                decision TEXT NOT NULL, result TEXT NOT NULL, duration_ms INTEGER NOT NULL,
                model TEXT, rows_returned INTEGER, total_tokens INTEGER
            )
        """)
        yield db


@contextmanager
def audit(operation: str, *, model: str | None = None):
    if operation not in OPERATIONS or model not in MODELS | {None}:
        raise ValueError("Unknown audit operation or model.")
    start = perf_counter()
    occurred_at = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    fields = {}
    with _open_audit():
        pass
    decision, result = "allow", "success"
    try:
        yield fields
    except PermissionError:
        decision, result = "deny", "blocked"
        raise
    except Exception:
        result = "error"
        raise
    finally:
        for field in ("rows_returned", "total_tokens"):
            value = fields.get(field)
            if value is not None and type(value) is not int:
                raise TypeError(f"{field} must be an integer.")
        duration_ms = round(1000 * (perf_counter() - start))
        with _open_audit() as db:
            db.execute("""
                INSERT INTO events (
                    occurred_at, operation, decision, result, duration_ms, model, rows_returned, total_tokens
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                occurred_at, operation, decision, result, duration_ms,
                model, fields.get("rows_returned"), fields.get("total_tokens"),
            ))
        attributes = {"lab.decision": decision, "lab.result": result}
        if model:
            attributes["gen_ai.request.model"] = model
        for field in ("rows_returned", "total_tokens"):
            if fields.get(field) is not None:
                attributes[f"lab.{field}"] = fields[field]
        trace_event(operation, duration_ms, attributes)


def recent_events(limit: int = 20) -> list[dict]:
    if not 1 <= limit <= 100:
        raise ValueError("Audit limit must be between 1 and 100.")
    with _open_audit() as db:
        return [dict(row) for row in db.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", [limit])]


def performance() -> list[dict]:
    with _open_audit() as db:
        operations = db.execute("""
            SELECT operation, count(*) AS requests, sum(result = 'error') AS errors,
                   sum(decision = 'deny') AS blocked, coalesce(sum(total_tokens), 0) AS tokens
            FROM events GROUP BY operation ORDER BY operation
        """).fetchall()
        samples = db.execute("""
            WITH ranked AS (
                SELECT operation, duration_ms,
                       row_number() OVER (PARTITION BY operation ORDER BY id DESC) AS recent
                FROM events WHERE result = 'success'
            )
            SELECT operation, duration_ms FROM ranked WHERE recent <= 100 ORDER BY duration_ms
        """).fetchall()
    by_operation = {}
    for operation, duration in samples:
        by_operation.setdefault(operation, []).append(duration)
    results = []
    for operation in operations:
        result = dict(operation)
        values = by_operation.get(result["operation"], [])
        if values:
            for percentile in (50, 95):
                result[f"p{percentile}_ms"] = values[(len(values) * percentile + 99) // 100 - 1]
        results.append(result)
    return results
