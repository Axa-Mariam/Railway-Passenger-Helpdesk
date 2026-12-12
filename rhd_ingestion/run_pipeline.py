"""Run circular extraction, chunking, JSON export, and ChromaDB indexing."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List

from rhd_ingestion.chunker import build_chunks
from rhd_ingestion.chroma_store import sync_chunks_to_chroma
from rhd_ingestion.extractor import extract_document


def run_ingestion(
    docs_dir: Path = Path("rhd_ingestion/documents"),
    output_dir: Path = Path("rhd_ingestion/output"),
    chunk_size: int = 800,
    overlap: int = 120,
) -> List[Dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    collected: List[Dict[str, object]] = []

    if docs_dir.exists():
        for src_file in sorted(docs_dir.iterdir()):
            if src_file.is_file() and src_file.suffix.lower() in {".pdf", ".html", ".htm"}:
                sections = extract_document(src_file)
                file_chunks = build_chunks(
                    source_name=src_file.name,
                    sections=sections,
                    chunk_size=chunk_size,
                    overlap=overlap,
                )
                collected.extend(file_chunks)

    (output_dir / "chunks.json").write_text(
        json.dumps(collected, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (output_dir / "final_chunks.json").write_text(
        json.dumps(collected, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    sync_chunks_to_chroma(collected)
    return collected


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest railway circulars into ChromaDB")
    parser.add_argument("--docs-dir", type=Path, default=Path("rhd_ingestion/documents"))
    parser.add_argument("--output-dir", type=Path, default=Path("rhd_ingestion/output"))
    parser.add_argument("--chunk-size", type=int, default=800)
    parser.add_argument("--overlap", type=int, default=120)
    args = parser.parse_args()

    chunks = run_ingestion(
        docs_dir=args.docs_dir,
        output_dir=args.output_dir,
        chunk_size=args.chunk_size,
        overlap=args.overlap,
    )
    print(f"Ingested and indexed {len(chunks)} chunks.")


if __name__ == "__main__":
    main()
