"""CLI check for querying ChromaDB circular chunks."""
from __future__ import annotations

import argparse
from rhd_ingestion.chroma_store import query_chroma


def main() -> None:
    parser = argparse.ArgumentParser(description="Test ChromaDB similarity retrieval")
    parser.add_argument("query", nargs="?", default="tatkal ticket refund rules")
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()

    hits = query_chroma(args.query, top_k=args.top_k)
    for idx, item in enumerate(hits, start=1):
        print(f"[{idx}] {item['source']} (page={item['page']}) dist={item['distance']}")
        print(f"    {str(item['text'])[:180]}...")


if __name__ == "__main__":
    main()
