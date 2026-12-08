"""
RHD Ingestion Pipeline Runner
Processes PDFs and HTML documents in `documents/` or `data/`, extracts English
and Hindi text, generates semantic chunks, writes `output/final_chunks.json`,
and optionally syncs to ChromaDB or runs evaluation to keep pipeline execution
aligned with project docs and evaluation.
"""

import argparse
import json
import logging
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

# Add current folder and project root to sys.path so standalone and package runs work
CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent

for p in (str(CURRENT_DIR), str(PROJECT_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

try:
    from .extractor import extract_document
    from .chunker import build_chunks
except ImportError:
    from extractor import extract_document
    from chunker import build_chunks

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("rhd_ingestion")


def find_documents_dir(custom_dir: Optional[str] = None) -> Path:
    """Finds documents directory whether run standalone or inside the project root."""
    if custom_dir:
        return Path(custom_dir).resolve()

    candidates = [
        PROJECT_ROOT / "documents",
        CURRENT_DIR / "documents",
        PROJECT_ROOT / "data",
        CURRENT_DIR / "data",
    ]
    for c in candidates:
        if c.exists() and any(c.glob("*.*")):
            return c
    return PROJECT_ROOT / "documents"


def _sync_chroma(output_file: Path) -> None:
    """Syncs chunks into ChromaDB vector store (no BM25/hybrid search)."""
    try:
        from rhd_ingestion.chroma_store import push_chunks_to_chroma

        push_chunks_to_chroma(chunks_path=str(output_file))
        logger.info("Synced chunks to ChromaDB vector store.")
    except Exception as exc:
        logger.warning(f"ChromaDB sync skipped or failed: {exc}")


def _run_evaluation(dataset_path: Optional[str] = None) -> None:
    """Runs eval/evaluate.py so pipeline and evaluation stay integrated."""
    eval_script = PROJECT_ROOT / "eval" / "evaluate.py"
    if not eval_script.exists():
        logger.warning(f"Evaluation script not found at {eval_script}")
        return

    cmd = [sys.executable, str(eval_script)]
    if dataset_path:
        cmd.extend(["--dataset", dataset_path])

    logger.info(f"Running integrated evaluation: {' '.join(cmd)}")
    subprocess.run(cmd, check=False)


def run(
    documents_dir: Optional[str] = None,
    output_path: Optional[str] = None,
    sync_chroma: bool = False,
    run_eval: bool = False,
    eval_dataset: Optional[str] = None,
) -> Path:
    docs_path = find_documents_dir(documents_dir)
    output_file = (
        Path(output_path).resolve()
        if output_path
        else (CURRENT_DIR / "output" / "final_chunks.json")
    )
    output_file.parent.mkdir(parents=True, exist_ok=True)

    logger.info(f"Scanning documents in: {docs_path}")
    doc_paths: List[Path] = sorted(docs_path.glob("*.*")) if docs_path.exists() else []

    total_chunks = []
    hindi_count = 0
    english_count = 0

    for path in doc_paths:
        if path.suffix.lower() not in {".pdf", ".html", ".htm"}:
            continue

        filename = path.name
        logger.info(f"Processing: {filename}")

        pages_data = extract_document(str(path))
        if not pages_data:
            logger.warning(f"No text extracted from {filename} (might be scanned raster image).")
            continue

        file_chunks = build_chunks(
            pages_data,
            source_filename=filename,
            chunk_size=650,
            chunk_overlap=120,
        )

        for ch in file_chunks:
            meta = ch.get("metadata") if isinstance(ch.get("metadata"), dict) else {}
            if meta.get("language") == "hi":
                hindi_count += 1
            else:
                english_count += 1

        total_chunks.extend(file_chunks)
        logger.info(f"  -> Generated {len(file_chunks)} chunks from {filename}")

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(total_chunks, f, ensure_ascii=False, indent=2)

    logger.info("=" * 50)
    logger.info("SUCCESS: Ingestion complete!")
    logger.info(f"Total Chunks Generated: {len(total_chunks)}")
    logger.info(f"  - English Chunks: {english_count}")
    logger.info(f"  - Hindi Chunks:   {hindi_count}")
    logger.info(f"Saved final chunks to: {output_file}")
    logger.info("=" * 50)

    if sync_chroma:
        _sync_chroma(output_file)

    if run_eval:
        _run_evaluation(eval_dataset)

    return output_file


def main() -> None:
    parser = argparse.ArgumentParser(description="RHD Ingestion Pipeline Runner")
    parser.add_argument("--docs-dir", type=str, default=None, help="Path to documents folder")
    parser.add_argument("--output", type=str, default=None, help="Path to output JSON file")
    parser.add_argument(
        "--sync-chroma",
        action="store_true",
        help="Push generated chunks to ChromaDB vector store",
    )
    parser.add_argument(
        "--eval",
        action="store_true",
        help="Run eval/evaluate.py after pipeline execution",
    )
    parser.add_argument(
        "--dataset",
        type=str,
        default=None,
        help="Optional dataset path passed to eval/evaluate.py",
    )
    args = parser.parse_args()

    run(
        documents_dir=args.docs_dir,
        output_path=args.output,
        sync_chroma=args.sync_chroma,
        run_eval=args.eval,
        eval_dataset=args.dataset,
    )


if __name__ == "__main__":
    main()