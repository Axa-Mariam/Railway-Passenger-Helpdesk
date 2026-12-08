"""
Answer synthesis and source citation formatting for the Railway Helpdesk.
"""

from typing import Any, Dict, List, Optional

from helpdesk.llm import generate_text


def format_sources(chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    formatted: List[Dict[str, Any]] = []
    seen = set()
    for ch in chunks:
        meta = ch.get("metadata") if isinstance(ch.get("metadata"), dict) else {}
        doc = meta.get("doc") or meta.get("source") or "unknown_source"
        page = meta.get("page")
        if page == -1:
            page = None
        key = (doc, page)
        if key not in seen:
            seen.add(key)
            formatted.append({"doc": doc, "page": page})
    return formatted


def synthesize_rule_answer(question: str, chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not chunks:
        return {
            "answer": "I don't know based on the available railway circulars and documents.",
            "sources": [],
            "sql": None,
            "dont_know": True,
        }

    sources = format_sources(chunks)
    context_blocks = []
    for idx, ch in enumerate(chunks, start=1):
        meta = ch.get("metadata") if isinstance(ch.get("metadata"), dict) else {}
        doc = meta.get("doc") or meta.get("source") or "unknown_source"
        page = meta.get("page")
        loc = f"{doc}, page {page}" if page is not None else str(doc)
        context_blocks.append(f"[{idx}] ({loc})\n{ch.get('text', '').strip()}")

    context_str = "\n\n".join(context_blocks)
    llm_answer = generate_text(
        prompt=(
            "Answer the user's question using ONLY the provided railway rule excerpts. "
            "If the excerpts do not contain the answer, reply with 'I don't know'.\n\n"
            f"Excerpts:\n{context_str}\n\n"
            f"Question: {question}"
        ),
        system_instruction="You are a grounded railway passenger helpdesk assistant. Never invent rules.",
    )

    if llm_answer:
        is_dk = "i don't know" in llm_answer.lower()
        return {
            "answer": llm_answer,
            "sources": [] if is_dk else sources,
            "sql": None,
            "dont_know": is_dk,
        }

    # Deterministic fallback from top chunk text when no LLM key is set
    snippet = chunks[0].get("text", "").strip()
    if not snippet:
        return {
            "answer": "I don't know based on the available railway circulars and documents.",
            "sources": [],
            "sql": None,
            "dont_know": True,
        }

    return {
        "answer": snippet[:600],
        "sources": sources,
        "sql": None,
        "dont_know": False,
    }


def synthesize_timetable_answer(
    question: str,
    sql: Optional[str],
    rows: List[Dict[str, Any]],
    error: Optional[str] = None,
) -> Dict[str, Any]:
    if error or not rows:
        return {
            "answer": "I don't know or could not find matching timetable records for your query.",
            "sources": [],
            "sql": sql,
            "dont_know": True,
        }

    preview_rows = rows[:15]
    llm_answer = generate_text(
        prompt=(
            "Summarize the SQL query results clearly to answer the user's timetable question.\n\n"
            f"Question: {question}\n"
            f"SQL: {sql}\n"
            f"Rows: {preview_rows}"
        ),
        system_instruction="Provide a clear, accurate timetable answer based only on the returned rows.",
    )

    if llm_answer:
        return {
            "answer": llm_answer,
            "sources": [],
            "sql": sql,
            "dont_know": False,
        }

    formatted_lines = [
        ", ".join(f"{k}: {v}" for k, v in row.items() if v is not None)
        for row in preview_rows
    ]
    return {
        "answer": "\n".join(f"- {line}" for line in formatted_lines),
        "sources": [],
        "sql": sql,
        "dont_know": False,
    }