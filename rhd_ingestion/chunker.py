"""Create overlapping chunks from extracted circular sections."""
from __future__ import annotations

from typing import Dict, List


def _clean_page(raw_page: object) -> int | None:
    if raw_page in (None, -1, ""):
        return None
    try:
        num = int(raw_page)
        return None if num == -1 else num
    except (TypeError, ValueError):
        return None


def build_chunks(
    source_name: str,
    sections: List[Dict[str, object]],
    chunk_size: int = 800,
    overlap: int = 120,
) -> List[Dict[str, object]]:
    if chunk_size <= overlap:
        raise ValueError("chunk_size must be larger than overlap")

    step = chunk_size - overlap
    output: List[Dict[str, object]] = []
    seq = 0

    for sec in sections:
        body = str(sec.get("text", "")).strip()
        if not body:
            continue
        page = _clean_page(sec.get("page"))

        offset = 0
        while offset < len(body):
            segment = body[offset : offset + chunk_size].strip()
            if segment:
                seq += 1
                output.append(
                    {
                        "id": f"{source_name}::chunk_{seq}",
                        "source": source_name,
                        "page": page,
                        "text": segment,
                    }
                )
            offset += step

    return output
