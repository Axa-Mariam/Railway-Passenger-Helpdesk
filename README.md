Railway Passenger Help Desk

An end-to-end, bilingual (English and Hindi) AI help desk for Indian Railways passengers. The system combines ChromaDB vector retrieval over extracted railway circulars/policies with a read-only Text-to-SQL engine over SQLite timetable data, integrated with an end-to-end evaluation suite.
1. System Architecture
Plaintext

                       [Passenger Query (CLI / ask.py / pipeline.py)]
                                          │
                                          ▼
                               [helpdesk/pipeline.py]
                      (Query Router & Safety / Scope Guard)
                     ╱                                       ╲
     Timetable / Train Schedules                      Rules / Circulars / Policy
               │                                                   │
               ▼                                                   ▼
    [Read-Only Text-to-SQL]                            [ChromaDB Vector Search]
 - SELECT / WITH only (?mode=ro)                     - 145 Chunks (final_chunks.json)
 - Blocks write/DDL queries                           - 384-d embeddings (all-MiniLM-L6-v2)
               │                                                   │
               ▼                                                   ▼
   [SQLite: rail timetable.db]                             [helpdesk/answer.py]
               │                                                   │
               └──────────────────────────┬────────────────────────┘
                                          ▼
                             [Structured Response Dict]
                       - answer
                       - sources (doc & normalized page)
                       - sql
                       - dont_know

2. How Each Component Works
Ingestion & Vector Indexing (rhd_ingestion/)

    Extraction (extractor.py): Extracts text from PDFs and HTML documents (English and Hindi), with OCR fallback for scanned pages.

    Chunking (chunker.py): Splits text hierarchically using paragraph breaks, line breaks, Hindi Purna Viram (।), and sentence punctuation with sliding-window overlap (~120 characters) and metadata (source/doc, page, date, authority, language, chunk_index).

    Orchestrator (run_pipeline.py): Builds rhd_ingestion/output/final_chunks.json (145 chunks across 7 documents), supports --sync-chroma to index into ChromaDB, and supports --eval to trigger evaluation directly.

    Vector Store (chroma_store.py): Indexes and queries chunks in persistent ChromaDB (rhd_ingestion/chroma_db/) using vector similarity (no BM25 or hybrid search).

Help Desk Pipeline (helpdesk/)

    Pipeline (pipeline.py): Blocks unsafe/write/mutation requests (dont_know: True), routes timetable queries to SQL, and routes policy/rule queries to ChromaDB vector retrieval.

    Loader & Normalization (ingest.py): Loads chunks from rhd_ingestion/output/final_chunks.json (or index/chunks.json) and normalizes HTML page: -1 values to None (null in JSON).

    Retrieval (search.py): Queries ChromaDB vector search (search_chroma) with a fallback over normalized local chunks if ChromaDB is unavailable.

    Read-Only SQL (sql.py): Connects to the timetable SQLite database in read-only mode (?mode=ro), dynamically inspects table/column schemas, and permits only read-only SELECT / WITH queries.

    Answer Synthesis (answer.py) & LLM Wrapper (llm.py): Synthesizes grounded answers with {"doc": ..., "page": ...} citations (using None for HTML/undated pages) and returns "I don't know" (dont_know: True) when out of scope or unsupported.

Evaluation Suite (eval/)

    Runner (evaluate.py): Executes helpdesk.pipeline.ask() end-to-end against eval/sample_questions.json and eval/test_set.json, validates output schema, "I don't know" behavior, source formatting, and SQL routing, and supports --run-ingest to invoke rhd_ingestion beforehand.

    Datasets & Notes (sample_questions.json, test_set.json, experiments.md): Covers rule questions, timetable questions, out-of-scope "I don't know" questions, and write/unsafe query rejections.

3. Repository Structure
Plaintext

Railway-Passenger-Help-Desk/
├── README.md
├── ask.py                         # Optional CLI entry point
├── rhd_ingestion/
│   ├── __init__.py
│   ├── extractor.py
│   ├── chunker.py
│   ├── run_pipeline.py
│   ├── chroma_store.py
│   ├── documents/                 # Source PDF & HTML documents
│   ├── output/
│   │   └── final_chunks.json      # 145 structured chunks
│   └── chroma_db/                 # Persistent ChromaDB index
├── helpdesk/
│   ├── __init__.py
│   ├── answer.py
│   ├── ingest.py
│   ├── llm.py
│   ├── pipeline.py
│   ├── search.py
│   ├── sql.py
│   └── database/
│       ├── rail timetable.db      # SQLite timetable database
│       └── schema.md
└── eval/
    ├── evaluate.py
    ├── sample_questions.json
    ├── test_set.json
    └── experiments.md

4. Setup & Installation

    Clone the repository:
    Bash

    git clone https://github.com/Axa-Mariam/Railway-Passenger-Help-Desk.git
    cd Railway-Passenger-Help-Desk

    Create and activate a virtual environment:
    Bash

    python -m venv venv
    # Windows:
    .\venv\Scripts\activate
    # Linux / macOS:
    source venv/bin/activate

    Install dependencies:
    Bash

    pip install -r requirements.txt

    Configure environment variables:
    Create a .env file in the repository root if using Gemini:
    Code snippet

    GEMINI_API_KEY=your_api_key_here

5. Running the Pipeline & Evaluation
Run Ingestion & Sync to ChromaDB
Bash

python rhd_ingestion/run_pipeline.py --sync-chroma

Run Ingestion + Integrated Evaluation
Bash

python rhd_ingestion/run_pipeline.py --sync-chroma --eval --dataset eval/sample_questions.json

Run Evaluation Directly
Bash

python eval/evaluate.py --dataset eval/sample_questions.json
python eval/evaluate.py --dataset eval/test_set.json

Query via Python (helpdesk.pipeline.ask)
Python

from helpdesk.pipeline import ask

print(ask("What is the Advance Reservation Period (ARP) for train tickets?"))
print(ask("Which trains run from Kochi to Bengaluru?"))