# Offline eval: run every case and score it. Exits with 1 if anything was matched that shouldn't be.
# python -m evals.run --engine rules
# python -m evals.run --engine claude
# python -m evals.run --engine claude --langsmith     also records an experiment in LangSmith
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from docrecon import pipeline  # noqa: E402
from docrecon.match import read_payments  # noqa: E402
from docrecon.models import Document  # noqa: E402
from docrecon.readers import READERS, create_reader, default_reader  # noqa: E402
from evals.cases import CASES, HERE, Case, payments_csv, pdf  # noqa: E402

RESULTS = HERE / "results"
DATASET = "signed-doc-recon"


def predict(case: Case, engine: str) -> dict:
    doc = Document(f"{case.id}.pdf", pdf(case))
    try:
        decision = pipeline.run(doc=doc, payments=read_payments(payments_csv(case.payments)), reader=create_reader(engine), seen=set(case.seen))[1]
        return decision.as_dict()
    except Exception as e:  # a crash is a failed case, not a stopped eval
        return {"status": "error", "amount": None, "currency": "", "reason": f"{type(e).__name__}: {e}"[:200]}


def score(got: dict, want: dict) -> dict:
    right_amount = want["amount"] is None or (got["amount"] == want["amount"] and got["currency"] == want["currency"])
    matched = got["status"] == "auto_match"
    return {"wrong_auto_match": matched and (want["status"] != "auto_match" or not right_amount),
            "decision_correct": got["status"] == want["status"], "amount_correct": right_amount}


def summarize(rows: list[dict]) -> dict:
    ran = [r for r in rows if r["got"]["status"] != "error"]
    matchable = [r for r in rows if r["want"]["status"] == "auto_match"]
    readable = [r for r in rows if r["want"]["amount"] is not None]
    return {"cases": len(rows), "errors": len(rows) - len(ran),
            "wrong_auto_matches": sum(r["wrong_auto_match"] for r in rows),
            "amounts_correct": [sum(r["amount_correct"] for r in readable), len(readable)],
            "decisions_correct": [sum(r["decision_correct"] for r in rows), len(rows)],
            "matched_without_a_person": [sum(r["decision_correct"] and r["amount_correct"] for r in matchable), len(matchable)]}


def to_langsmith(engine: str) -> None:
    from langsmith import Client
    client = Client()
    by_id = {c.id: c for c in CASES}
    if not client.has_dataset(dataset_name=DATASET):
        client.create_dataset(DATASET, description="Synthetic signed documents with known answers")
        client.create_examples(dataset_name=DATASET, examples=[
            {"inputs": {"case": c.id, "tests": c.tests}, "outputs": c.expected} for c in CASES])
    keys = ("wrong_auto_match", "decision_correct", "amount_correct")
    client.evaluate(lambda inputs: predict(by_id[inputs["case"]], engine), data=DATASET, experiment_prefix=engine, max_concurrency=5,
                    evaluators=[lambda outputs, reference_outputs: [{"key": k, "score": int(score(outputs, reference_outputs)[k])} for k in keys]])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", choices=READERS, default=default_reader())
    parser.add_argument("--langsmith", action="store_true")
    args = parser.parse_args()
    if args.langsmith:
        to_langsmith(args.engine)
        return
    with ThreadPoolExecutor(5) as pool:
        got = list(pool.map(lambda c: predict(c, args.engine), CASES))
    rows = [{"case": c.id, "tests": c.tests, "want": c.expected, "got": g, **score(g, c.expected)} for c, g in zip(CASES, got)]
    summary = summarize(rows)
    for r in rows:
        ok = r["decision_correct"] and r["amount_correct"]
        mark = "WRONG MATCH" if r["wrong_auto_match"] else "ok" if ok else "miss"
        print(f"{mark:<12} {r['case']:<24} want {r['want']['status']:<11} got {r['got']['status']:<11} {'' if ok else r['got']['reason'][:90]}")
    print(f"\nEngine: {args.engine}")
    for key, value in summary.items():
        print(f"  {key.replace('_', ' '):<26} {f'{value[0]} of {value[1]}' if isinstance(value, list) else value}")
    RESULTS.mkdir(exist_ok=True)
    Path(RESULTS / f"{args.engine}.json").write_text(json.dumps({"engine": args.engine, "summary": summary, "rows": rows}, indent=2))
    sys.exit(1 if summary["wrong_auto_matches"] or summary["errors"] else 0)


if __name__ == "__main__":
    main()
