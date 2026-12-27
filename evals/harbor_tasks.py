# Turn the cases into Harbor tasks: one sandbox per case, with the answer kept out of the agent's reach.
# python -m evals.harbor_tasks        writes evals/tasks/<case>/
# `harbor run --agent oracle` checks the tasks themselves. See the README for running the pipeline.
import json
import shutil

from evals.cases import CASES, HERE, payments_csv, pdf

ROOT = HERE.parent
TASKS = HERE / "tasks"

INSTRUCTION = """Reconcile the signed document `/case/document.pdf` with the payments in `/case/payments.csv`.
{seen}
Write `/app/decision.json` with these keys:

- `status`: `auto_match` if the document is signed and the payments settle the agreed amount in full, counting only an
  early-payment discount taken in time and provider fees as valid differences. `reject` if the document is unsigned, is not an
  invoice or contract, or was matched before. Otherwise `review`.
- `amount`: the final agreed amount including tax, as a string with two decimals like "1234.56".
- `currency`: its ISO 4217 code.

In the payments file, `amount` is the money received and `fee` is what the provider kept.
"""
DOCKERFILE = """FROM python:3.12-slim
WORKDIR /app
COPY project /opt/docrecon
RUN pip install --no-cache-dir /opt/docrecon
COPY case /case
"""
TOML = """schema_version = "1.4"

[task]
name = "docrecon/{id}"
version = "0.1.0"
description = "{tests}"

[verifier]
timeout_sec = 60.0

[agent]
timeout_sec = 300.0

[environment]
network_mode = "public"
build_timeout_sec = 600.0
"""
TEST_SH = """#!/bin/bash
python3 /tests/check.py && echo 1 > /logs/verifier/reward.txt || echo 0 > /logs/verifier/reward.txt
"""
CHECK = '''import json

want = json.load(open("/tests/expected.json"))
got = json.load(open("/app/decision.json"))
keys = ["status"] if want["amount"] is None else ["status", "amount", "currency"]
wrong = {k: (got.get(k), want[k]) for k in keys if got.get(k) != want[k]}
print("PASS" if not wrong else f"FAIL (got, want): {wrong}")
raise SystemExit(bool(wrong))
'''


def main() -> None:
    shutil.rmtree(TASKS, ignore_errors=True)
    for case in CASES:
        task = TASKS / case.id
        env = task / "environment"
        (env / "case").mkdir(parents=True)
        (task / "tests").mkdir()
        (task / "solution").mkdir()
        shutil.copytree(ROOT / "docrecon", env / "project" / "docrecon", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(ROOT / "pyproject.toml", env / "project")
        (env / "Dockerfile").write_text(DOCKERFILE)
        (env / "case" / "document.pdf").write_bytes(pdf(case))
        (env / "case" / "payments.csv").write_text(payments_csv(case.payments))
        (env / "case" / "seen.txt").write_text(" ".join(case.seen))
        seen = f"\nAlready matched earlier: {', '.join(case.seen)}.\n" if case.seen else ""
        (task / "instruction.md").write_text(INSTRUCTION.format(seen=seen))
        (task / "task.toml").write_text(TOML.format(id=case.id, tests=case.tests))
        expected = json.dumps(case.expected, indent=2)
        (task / "tests" / "expected.json").write_text(expected)
        (task / "tests" / "check.py").write_text(CHECK)
        (task / "tests" / "test.sh").write_text(TEST_SH)
        (task / "solution" / "solve.sh").write_text(f"#!/bin/bash\ncat > /app/decision.json <<'EOF'\n{expected}\nEOF\n")
    print(f"Wrote {len(CASES)} Harbor tasks to {TASKS}")


if __name__ == "__main__":
    main()
