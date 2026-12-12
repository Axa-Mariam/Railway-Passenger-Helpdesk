"""Store and query railway policy chunks in ChromaDB."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List
import chromadb


DEFAULT_CHROMA_DIR = Path("rhd_ingestion/chroma_db")
DEFAULT_COLLECTION = "railway_circulars"


def get_chroma_collection(
    persist_dir: str | Path = DEFAULT_CHROMA_DIR,
    collection_name: str = DEFAULT_COLLECTION,
):
    store_path = Path(os.getenv("CHROMA_PERSIST_DIR", str(persist_dir)))
    store_path.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(store_path))
    col_name = os.getenv("CHROMA_COLLECTION_NAME", collection_name)
    return client.get_or_create_collection(name=col_name)


def sync_chunks_to_chroma(
    chunks: List[Dict[str, object]],
    persist_dir: str | Path = DEFAULT_CHROMA_DIR,
    collection_name: str = DEFAULT_COLLECTION,
) -> int:
    collection = get_chroma_collection(persist_dir=persist_dir, collection_name=collection_name)
    if not chunks:
        return 0

    ids = [str(item["id"]) for item in chunks]
    documents = [str(item["text"]) for item in chunks]
    metadatas = []
    for item in chunks:
        page_val = item.get("page")
        metadatas.append(
            {
                "source": str(item.get("source", "unknown")),
                "page": -1 if page_val is None else int(page_val),
            }
        )

    collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
    return len(chunks)


def query_chroma(
    query_text: str,
    top_k: int = 5,
    persist_dir: str | Path = DEFAULT_CHROMA_DIR,
    collection_name: str = DEFAULT_COLLECTION,
) -> List[Dict[str, object]]:
    collection = get_chroma_collection(persist_dir=persist_dir, collection_name=collection_name)
    res = collection.query(query_texts=[query_text], n_results=top_k)

    docs = (res.get("documents") or [[]])[0]
    metas = (res.get("metadatas") or [[]])[0]
    dists = (res.get("distances") or [[]])[0]

    results: List[Dict[str, object]] = []
    for idx, doc_text in enumerate(docs):
        meta = metas[idx] if idx < len(metas) and metas[idx] else {}
        raw_page = meta.get("page")
        page = None if raw_page in (None, -1) else raw_page
        dist = dists[idx] if idx < len(dists) else None
        results.append(
            {
                "source": meta.get("source", "unknown"),
                "page": page,
                "text": doc_text,
                "distance": dist,
            }
        )
    return results
