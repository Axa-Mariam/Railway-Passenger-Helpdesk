"""
Vector retrieval module backed by ChromaDB (rhd_ingestion.chroma_store),
with a normalized chunk-list fallback when ChromaDB is unavailable.
No BM25 or hybrid search is used.
"""

from typing import Any, Dict, List, Optional

from helpdesk.ingest import load_chunks, normalize_chunk

try:
    from rhd_ingestion.chroma_store import search_chroma
except ImportError:  # pragma: no cover
    search_chroma = None


def search_documents(
    question: str,
    k: int = 3,
    language_filter: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Retrieves top-k relevant rule/circular chunks via ChromaDB vector search,
    falling back to local chunk matching if ChromaDB is not initialized.
    """
    q = (question or "").strip()
    if not q:
        return []

    if search_chroma is not None:
        try:
            raw_res = search_chroma(query=q, k=k, language_filter=language_filter)
            docs = (raw_res.get("documents") or [[]])[0]
            metas = (raw_res.get("metadatas") or [[]])[0]
            ids = (raw_res.get("ids") or [[]])[0]
            distances = (raw_res.get("distances") or [[]])[0]

            hits: List[Dict[str, Any]] = []
            for i, text in enumerate(docs):
                if not text:
                    continue
                meta = metas[i] if i < len(metas) and isinstance(metas[i], dict) else {}
                chunk_id = ids[i] if i < len(ids) else f"chroma_{i}"
                dist = distances[i] if i < len(distances) else None
                item = normalize_chunk(
                    {"id": chunk_id, "text": text, "metadata": meta},
                    idx=i,
                )
                item["distance"] = dist
                hits.append(item)
            if hits:
                return hits[:k]
        except Exception:
            pass

    # Fallback over normalized local chunks
    chunks = load_chunks()
    if language_filter:
        chunks = [c for c in chunks if c["metadata"].get("language") == language_filter]

    terms = [t.lower() for t in q.split() if len(t) > 1]
    scored = []
    for c in chunks:
        txt_lower = c["text"].lower()
        score = sum(1 for t in terms if t in txt_lower)
        if score > 0:
            scored.append((score, c))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [c for _, c in scored[:k]]