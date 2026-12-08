"""
Read-only SQLite helper for querying the railway timetable database.
Enforces SELECT/WITH-only read access and opens SQLite in read-only mode (?mode=ro).
"""

import re
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

from helpdesk.llm import generate_text

HELPDESK_DIR = Path(__file__).resolve().parent
DB_CANDIDATES = [
    HELPDESK_DIR / "database" / "rail timetable.db",
    HELPDESK_DIR / "database" / "rail_timetable.db",
]

FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|PRAGMA|VACUUM|REINDEX|BEGIN|COMMIT|ROLLBACK|SAVEPOINT|RELEASE)\b",
    re.IGNORECASE,
)


def get_db_path(db_path: Optional[str] = None) -> Optional[Path]:
    if db_path:
        p = Path(db_path)
        return p if p.exists() else None
    for candidate in DB_CANDIDATES:
        if candidate.exists():
            return candidate
    return None


def is_safe_read_only_sql(sql: str) -> bool:
    if not sql or not isinstance(sql, str):
        return False
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        return False
    # Disallow stacked statements
    if ";" in cleaned:
        return False
    if FORBIDDEN_SQL_PATTERN.search(cleaned):
        return False
    return bool(re.match(r"^(SELECT|WITH)\b", cleaned, re.IGNORECASE))


def _connect_readonly(path: Path) -> sqlite3.Connection:
    encoded = quote(str(path.resolve()))
    uri = f"file:{encoded}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def get_schema_summary(db_path: Optional[str] = None) -> str:
    path = get_db_path(db_path)
    if path is None:
        return ""
    try:
        with _connect_readonly(path) as conn:
            tables = conn.execute(
                "SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
            lines = []
            for row in tables:
                t_name = row["name"]
                cols = conn.execute(f"PRAGMA table_info(\"{t_name}\")").fetchall()
                col_defs = ", ".join(f"{c['name']} ({c['type']})" for c in cols)
                lines.append(f"Table {t_name}: {col_defs}")
            return "\n".join(lines)
    except Exception:
        return ""


def execute_readonly_sql(
    sql: str,
    db_path: Optional[str] = None,
    limit: int = 25,
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    if not is_safe_read_only_sql(sql):
        return [], "Blocked unsafe or non-read-only SQL statement."

    path = get_db_path(db_path)
    if path is None:
        return [], "Timetable database file not found."

    query = sql.strip().rstrip(";")
    if not re.search(r"\bLIMIT\b", query, re.IGNORECASE):
        query = f"{query} LIMIT {int(limit)}"

    try:
        with _connect_readonly(path) as conn:
            cursor = conn.execute(query)
            rows = [dict(r) for r in cursor.fetchall()]
            return rows, None
    except Exception as exc:
        return [], f"SQL execution error: {exc}"


def generate_and_run_timetable_sql(
    question: str,
    db_path: Optional[str] = None,
) -> Tuple[Optional[str], List[Dict[str, Any]], Optional[str]]:
    """
    Generates a read-only SQLite query from the question and schema,
    then executes it against the read-only timetable database.
    """
    schema = get_schema_summary(db_path)
    if not schema:
        return None, [], "Timetable database schema unavailable."

    prompt = (
        "Given the SQLite schema below, write ONE safe read-only SQLite SELECT query "
        "to answer the user's timetable question. Return ONLY the SQL query with no markdown.\n\n"
        f"Schema:\n{schema}\n\n"
        f"Question: {question}"
    )
    sql = generate_text(
        prompt=prompt,
        system_instruction="You generate only read-only SQLite SELECT queries.",
    )
    if not sql:
        # Lightweight deterministic fallback when no LLM API key is set
        sql = _fallback_sql(question, schema)

    if not sql or not is_safe_read_only_sql(sql):
        return sql, [], "Generated SQL was not a safe read-only SELECT query."

    rows, err = execute_readonly_sql(sql, db_path=db_path)
    return sql, rows, err


def _fallback_sql(question: str, schema: str) -> Optional[str]:
    table_match = re.search(r"Table\s+([A-Za-z0-9_]+):\s*([^\n]+)", schema)
    if not table_match:
        return None
    table_name = table_match.group(1)
    cols_raw = table_match.group(2)
    col_names = [c.split("(")[0].strip() for c in cols_raw.split(",") if c.strip()]
    if not col_names:
        return None

    train_no_match = re.search(r"\b(\d{4,5})\b", question)
    if train_no_match:
        num = train_no_match.group(1)
        for c in col_names:
            if any(k in c.lower() for k in ("train_no", "train_number", "number", "id")):
                return f'SELECT * FROM "{table_name}" WHERE CAST("{c}" AS TEXT) = \'{num}\' LIMIT 20'

    return f'SELECT * FROM "{table_name}" LIMIT 10'