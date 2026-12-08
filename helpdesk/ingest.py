"""
Chunk loader and normalizer for Railway Helpdesk.
Reads pre-built chunks from rhd_ingestion/output/final_chunks.json (or index/chunks.json)
and normalizes page=-1 to None.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _normalize_page(page_val: Any) -> Optional[int]:
    if page_val is None or page_val == -1:
        return None
    try:
        p = int(page_val)
        return None if p < 0 else p
    except (TypeError, ValueError):
        return None


def normalize_chunk(raw: Dict[str, Any], idx: int = 0) -> Dict[str, Any]:
    meta = raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {}
    doc = (
        meta.get("source")
        or meta.get("doc")
        or raw.get("source")
        or raw.get("doc")
        or "unknown_source"
    )
    page = _normalize_page(meta.get("page") if "page" in meta else raw.get("page"))
    text = raw.get("text") or raw.get("content") or ""

    normalized_meta = {
        **meta,
        "doc": doc,
        "source": doc,
        "page": page,
        "language": meta.get("language") or raw.get("language") or "en",
    }

    return {
        "id": raw.get("id") or f"chunk_{idx}",
        "text": str(text),
        "metadata": normalized_meta,
    }


def load_chunks(chunks_path: Optional[str] = None) -> List[Dict[str, Any]]:
    candidates: List[Path] = []
    if chunks_path:
        candidates.append(Path(chunks_path))
    candidates.extend(
        [
            PROJECT_ROOT / "rhd_ingestion" / "output" / "final_chunks.json",
            PROJECT_ROOT / "index" / "chunks.json",
        ]
    )

    for path in candidates:
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return [normalize_chunk(c, i) for i, c in enumerate(data) if isinstance(c, dict)]

    return []