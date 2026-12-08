# Evaluation Notes & Experiments

## Retrieval Configuration
- **Active Retriever:** ChromaDB persistent vector similarity search (`railway_passenger_rules` collection via `rhd_ingestion/chroma_store.py`), with local chunk JSON fallback (`rhd_ingestion/output/final_chunks.json` / `helpdesk/ingest.py`).
- **BM25 / Hybrid Search:** Not used in this project. All documentation, evaluation scripts, and slides align with vector retrieval + read-only SQLite routing.

## Pipeline Integration
- `eval/evaluate.py` invokes `helpdesk.pipeline.ask(question)` directly across `eval/sample_questions.json` and `eval/test_set.json`, and supports `--run-ingest` to trigger `rhd_ingestion` before running checks.
- Every response is verified for consistent keys (`answer`, `sources`, `sql`, `dont_know`), normalized `page` values (`None` instead of `-1` for HTML/undated sources), and safe refusal (`dont_know: True`) on out-of-scope or write/mutating queries.

## Running Evaluation
```bash
python eval/evaluate.py --dataset eval/sample_questions.json
python eval/evaluate.py --dataset eval/test_set.json --run-ingest