"""
Main Railway Helpdesk orchestration pipeline.
Routes queries cleanly between read-only timetable SQL and ChromaDB vector rule retrieval,
blocks write/unsafe operations, and returns a uniform response contract.
"""

import re
from typing import Any, Dict

from helpdesk.answer import synthesize_rule_answer, synthesize_timetable_answer
from helpdesk.search import search_documents
from helpdesk.sql import (
    FORBIDDEN_SQL_PATTERN,
    generate_and_run_timetable_sql,
    get_db_path,
)

TIMETABLE_KEYWORDS = re.compile(
    r"\b(train|trains|timetable|schedule|arrival|arrive|departure|depart|station|route|stop|stops|direct|between|from\s+\w+\s+to\s+\w+)\b",
    re.IGNORECASE,
)


def _is_unsafe_or_write_request(question: str) -> bool:
    if not question:
        return True
    if FORBIDDEN_SQL_PATTERN.search(question):
        return True
    if re.search(
        r"\b(delete all|drop table|truncate|modify database|cancel my ticket|book ticket)\b",
        question,
        re.IGNORECASE,
    ):
        return True
    return False


def _route_query(question: str) -> str:
    if re.search(r"\b(\d{4,5})\b", question) and TIMETABLE_KEYWORDS.search(question):
        return "sql"
    if TIMETABLE_KEYWORDS.search(question) and get_db_path() is not None:
        return "sql"
    return "rules"


def ask(question: str, k: int = 3) -> Dict[str, Any]:
    q = (question or "").strip()
    if not q:
        return {
            "answer": "I don't know. Please provide a valid question.",
            "sources": [],
            "sql": None,
            "dont_know": True,
        }

    if _is_unsafe_or_write_request(q):
        return {
            "answer": "I don't know. I can only answer read-only timetable and railway policy questions.",
            "sources": [],
            "sql": None,
            "dont_know": True,
        }

    route = _route_query(q)
    if route == "sql":
        sql, rows, err = generate_and_run_timetable_sql(q)
        return synthesize_timetable_answer(question=q, sql=sql, rows=rows, error=err)

    chunks = search_documents(question=q, k=k)
    return synthesize_rule_answer(question=q, chunks=chunks)