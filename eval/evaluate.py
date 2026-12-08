"""
End-to-end evaluation script for the Railway Passenger Helpdesk.
Integrates ingestion pipeline checks (rhd_ingestion.run_pipeline / chroma_store)
and evaluates helpdesk.pipeline.ask() using ChromaDB vector retrieval (no BM25/hybrid).
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from helpdesk.pipeline import ask


def ensure_ingestion_ready(run_ingest: bool = False) -> None:
    """Optionally runs rhd_ingestion pipeline and verifies chunks/Chroma availability."""
    ingestion_dir = PROJECT_ROOT / "rhd_ingestion"
    chunks_path = ingestion_dir / "output" / "final_chunks.json"

    if run_ingest:
        try:
            from rhd_ingestion import run_pipeline as rhd_run_pipeline
            from rhd_ingestion.chroma_store import push_chunks_to_chroma

            if hasattr(rhd_run_pipeline, "main"):
                rhd_run_pipeline.main()
            elif hasattr(rhd_run_pipeline, "run"):
                rhd_run_pipeline.run()
            if chunks_path.exists():
                push_chunks_to_chroma(chunks_path=str(chunks_path))
        except Exception as exc:
            print(f"[WARN] Ingestion run skipped or failed: {exc}")


def load_dataset(dataset_path: Path) -> List[Dict[str, Any]]:
    with open(dataset_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"Expected a JSON list in {dataset_path}")
    return data


def evaluate_item(item: Dict[str, Any]) -> Dict[str, Any]:
    qid = item.get("id", "UNKNOWN")
    category = item.get("category", "general")
    question = item["question"]
    expect_dk = item.get("expect_dont_know")
    requires_sources = bool(item.get("requires_sources", False))
    expected_keywords = [kw.lower() for kw in item.get("expected_keywords", [])]

    result = ask(question)
    answer = result.get("answer", "")
    sources = result.get("sources", [])
    sql = result.get("sql")
    dont_know = bool(result.get("dont_know", False))

    schema_valid = (
        isinstance(answer, str)
        and len(answer.strip()) > 0
        and isinstance(sources, list)
        and isinstance(dont_know, bool)
        and ("sql" in result)
    )

    dk_ok = True if expect_dk is None else (dont_know == bool(expect_dk))

    if dont_know:
        sources_ok = len(sources) == 0
    elif requires_sources:
        sources_ok = len(sources) > 0 and all(
            isinstance(s, dict) and "doc" in s and "page" in s and s["page"] != -1
            for s in sources
        )
    else:
        sources_ok = True

    sql_ok = True
    if category == "timetable" and not dont_know:
        sql_ok = isinstance(sql, str) and len(sql.strip()) > 0

    keyword_ok = True
    if expected_keywords:
        ans_lower = answer.lower()
        keyword_ok = any(kw in ans_lower for kw in expected_keywords)

    passed = schema_valid and dk_ok and sources_ok and sql_ok and keyword_ok

    return {
        "id": qid,
        "category": category,
        "question": question,
        "passed": passed,
        "dont_know": dont_know,
        "has_sql": bool(sql),
        "num_sources": len(sources),
        "answer_preview": answer[:140].replace("\n", " "),
        "checks": {
            "schema_valid": schema_valid,
            "dk_ok": dk_ok,
            "sources_ok": sources_ok,
            "sql_ok": sql_ok,
            "keyword_ok": keyword_ok,
        },
    }


def run_evaluation(dataset_path: Path, run_ingest: bool = False) -> Dict[str, Any]:
    ensure_ingestion_ready(run_ingest=run_ingest)
    items = load_dataset(dataset_path)
    details = [evaluate_item(item) for item in items]

    total = len(details)
    passed_count = sum(1 for d in details if d["passed"])
    pass_rate = (passed_count / total) if total > 0 else 0.0

    summary = {
        "dataset": str(dataset_path.relative_to(PROJECT_ROOT))
        if dataset_path.is_relative_to(PROJECT_ROOT)
        else str(dataset_path),
        "retriever": "chroma_vector (no bm25/hybrid)",
        "total": total,
        "passed": passed_count,
        "failed": total - passed_count,
        "pass_rate": round(pass_rate, 4),
        "results": details,
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Railway Helpdesk Pipeline")
    parser.add_argument(
        "--dataset",
        type=str,
        default=str(Path(__file__).resolve().parent / "sample_questions.json"),
        help="Path to evaluation JSON file (sample_questions.json or test_set.json)",
    )
    parser.add_argument(
        "--run-ingest",
        action="store_true",
        help="Run rhd_ingestion pipeline & Chroma upsert before evaluation",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="",
        help="Optional path to save evaluation report JSON",
    )
    args = parser.parse_args()

    dataset_path = Path(args.dataset)
    if not dataset_path.is_absolute():
        dataset_path = (PROJECT_ROOT / dataset_path).resolve()

    summary = run_evaluation(dataset_path=dataset_path, run_ingest=args.run_ingest)

    print(
        f"Evaluation ({summary['dataset']}) | Retriever: {summary['retriever']} | "
        f"Passed: {summary['passed']}/{summary['total']} ({summary['pass_rate'] * 100:.1f}%)"
    )
    for r in summary["results"]:
        status = "PASS" if r["passed"] else "FAIL"
        print(f"  [{status}] {r['id']} ({r['category']}): {r['question']} -> {r['answer_preview']}")

    if args.output:
        out_path = Path(args.output)
        if not out_path.is_absolute():
            out_path = (PROJECT_ROOT / out_path).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()