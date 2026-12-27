# read -> check quotes -> decide -> save. Traced in LangSmith when LANGSMITH_TRACING=true.
import os

from langsmith import Client, get_current_run_tree, traceable

from .grounding import ungrounded
from .match import decide
from .models import Decision, Document, Terms
from .pdf import pages
from .readers.base import Reader


def tracing() -> bool:
    return os.environ.get("LANGSMITH_TRACING", "").lower() == "true"


# The trace gets the file name and the result, never the PDF or the payments file.
@traceable(name="signed-doc-recon", process_inputs=lambda i: {"document": i["doc"].name, "engine": i["reader"].name},
           process_outputs=lambda o: {"terms": o[0].model_dump(), "decision": o[1].as_dict(), "problems": o[2]})
def run(doc: Document, payments: list[dict], reader: Reader, seen: set[str] = frozenset()
        ) -> tuple[Terms, Decision, list[str], str | None]:
    terms = reader.read(doc)
    problems = ungrounded(terms, pages(doc))
    tree = get_current_run_tree()
    return terms, decide(terms, problems, payments, seen), problems, str(tree.id) if tree else None


# Online evals: the quote check on every document, and each reviewer's verdict.
def feedback(run_id: str | None, key: str, ok: bool) -> None:
    if run_id and tracing():
        Client().create_feedback(run_id, key=key, score=int(ok))


# Runs documents through a reader and keeps the results. Both are passed in, so either can be swapped.
class Pipeline:
    def __init__(self, reader: Reader, store):
        self.reader, self.store = reader, store

    # The same file twice returns the first result.
    def process(self, doc: Document, payments: list[dict]) -> dict:
        if saved := self.store.get(doc.sha):
            return saved
        terms, decision, problems, run_id = run(doc=doc, payments=payments, reader=self.reader, seen=self.store.matched_numbers())
        self.store.save(doc, terms, decision, problems, payments, self.reader.name, run_id)
        feedback(run_id, "grounded", not problems)
        return self.store.get(doc.sha)
