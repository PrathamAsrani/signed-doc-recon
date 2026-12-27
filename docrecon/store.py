# One SQLite file: every document, what was read, what was decided, and what a person said about it.
import json
import sqlite3
from datetime import UTC, datetime

from .match import same_ref
from .models import Decision, Document, Terms

SCHEMA = """CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY, sha TEXT UNIQUE, name TEXT, source TEXT, doc_number TEXT, status TEXT,
  terms TEXT, decision TEXT, problems TEXT, payments TEXT, engine TEXT, verdict TEXT, run_id TEXT, created_at TEXT)"""


class Store:
    def __init__(self, path: str = "docrecon.sqlite"):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute(SCHEMA)

    def get(self, sha: str) -> dict | None:
        row = self.db.execute("SELECT * FROM documents WHERE sha=?", (sha,)).fetchone()
        return self._load(row) if row else None

    def all(self) -> list[dict]:
        return [self._load(r) for r in self.db.execute("SELECT * FROM documents ORDER BY id DESC")]

    @staticmethod
    def _load(row) -> dict:
        return {**row, **{k: json.loads(row[k]) for k in ("terms", "decision", "problems", "payments")}}

    def matched_numbers(self, except_id: int = -1) -> set[str]:
        return {r["doc_number"] for r in self.settled() if r["id"] != except_id}

    # The newest document with this number.
    def find(self, number: str) -> dict | None:
        return next((r for r in self.all() if same_ref(r["doc_number"], number)), None)

    def save(self, doc: Document, terms: Terms, decision: Decision, problems: list[str], payments: list[dict],
             engine: str, run_id: str | None) -> None:
        used = [p for p in payments if p["provider_reference"] in decision.payment_refs]
        with self.db:
            self.db.execute(
                "INSERT INTO documents (sha,name,source,doc_number,status,terms,decision,problems,payments,engine,run_id,created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (doc.sha, doc.name, doc.source, terms.doc_number, decision.status, terms.model_dump_json(),
                 json.dumps(decision.as_dict()), json.dumps(problems), json.dumps(used, default=str), engine, run_id,
                 datetime.now(UTC).isoformat(timespec="seconds")))

    # approved: match it. wrong: the decision was a mistake. rejected: rightly held back.
    def set_verdict(self, doc_id: int, verdict: str) -> None:
        with self.db:
            self.db.execute("UPDATE documents SET verdict=? WHERE id=?", (verdict, doc_id))

    # Documents that count as settled: matched by the rules or approved by a person.
    def settled(self) -> list[dict]:
        return [r for r in reversed(self.all()) if r["verdict"] == "approved" or (r["status"] == "auto_match" and r["verdict"] != "wrong")]
