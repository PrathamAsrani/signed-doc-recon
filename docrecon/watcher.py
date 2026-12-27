# Runs in the background: reads new bills, checks them, and tells a person whether each one can be paid.
import sys
import time
from pathlib import Path

from .advice import message
from .match import read_payments
from .notifiers import Notifier
from .pipeline import Pipeline
from .sources import Source


class Watcher:
    def __init__(self, source: Source, payments: Path, pipeline: Pipeline, notifiers: list[Notifier]):
        self.source, self.payments, self.pipeline, self.notifiers = source, payments, pipeline, notifiers

    # One pass. Returns how many new documents were read.
    def once(self) -> int:
        payments, new = read_payments(self.payments.read_text()), 0
        for doc in self.source.fetch():
            if self.pipeline.store.get(doc.sha):
                continue
            try:
                row = self.pipeline.process(doc, payments)
                new += 1
                if row["terms"]["doc_type"] != "other":  # stay quiet about attachments that aren't bills
                    self.notify(message(row))
            except Exception as e:
                self.log(doc.name, e)
        return new

    def forever(self, every: int) -> None:
        while True:
            try:
                self.once()
            except Exception as e:  # the mailbox can be down; try again on the next pass
                self.log("watch", e)
            time.sleep(every)

    def notify(self, text: str) -> None:
        for notifier in self.notifiers:
            try:
                notifier.send(text)
            except Exception as e:  # one broken channel must not silence the others
                self.log(type(notifier).__name__, e)

    @staticmethod
    def log(what: str, error: Exception) -> None:
        print(f"{what}: {error}", file=sys.stderr, flush=True)
