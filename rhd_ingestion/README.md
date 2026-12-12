# RHD Ingestion Module

Extracts PDF and HTML railway circulars, splits them into overlapping chunks with normalized metadata, writes JSON chunk outputs, and syncs embeddings into **ChromaDB**.

## Files
* `__init__.py` — Package initialization.
* `extractor.py` — Extracts text from `.pdf` (via PyMuPDF) and `.html`/`.htm` (via BeautifulSoup).
* `chunker.py` — Builds overlapping chunks and normalizes `-1`/missing page numbers to `None`.
* `chroma_store.py` — Persists and queries chunks using ChromaDB.
* `run_pipeline.py` — End-to-end ingestion CLI (`python -m rhd_ingestion.run_pipeline`).
* `test_search.py` — Quick retrieval check (`python -m rhd_ingestion.test_search`).
