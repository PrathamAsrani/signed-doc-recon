# No network and no key needed.
import csv
import io

import pytest

from docrecon import sources
from docrecon.advice import advice, check
from docrecon.export import ORDERS_V1, orders_csv
from docrecon.grounding import ungrounded
from docrecon.match import decide, read_payments
from docrecon.models import Document, Terms, money, parse_amount
from docrecon.pdf import pages
from docrecon.pipeline import Pipeline
from docrecon.readers import RulesReader
from docrecon.sources import FileSource, MailboxSource
from docrecon.store import Store
from docrecon.watcher import Watcher
from evals.cases import CASES, payments_csv, pdf

BY_ID = {c.id: c for c in CASES}


def doc(case_id):
    return Document(f"{case_id}.pdf", pdf(BY_ID[case_id]))


def payments(case_id):
    return read_payments(payments_csv(BY_ID[case_id].payments))


# What a perfect reader returns where the regex baseline is wrong. Shows the rules alone give the right decision.
CORRECT_READING = {
    "net-and-gross": dict(amount_text="11,900.00", amount_quote="Payable including VAT: EUR 11,900.00"),
    "contract-prose": dict(amount_text="18,750.00", amount_quote="pays a one-time fee of EUR 18,750.00", amount_page=1, currency="EUR"),
    "amended-contract": dict(amount_text="16,500.00", amount_quote="EUR 16,500.00.", amount_page=2),
    "amount-in-old-contract": dict(amount_text="16,500.00", amount_quote="is replaced by EUR 16,500.00.", amount_page=2),
    "blank-signature": dict(signed=False, signature_quote=""),
    "deposit-already-paid": dict(amount_text="20,000.00", amount_quote="Balance now payable: EUR 20,000.00"),
}


def truth(case) -> Terms:
    return RulesReader().read(doc(case.id)).model_copy(update=CORRECT_READING.get(case.id, {}))


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_correct_reading_gives_the_expected_decision(case):
    document = doc(case.id)
    terms = truth(case)
    problems = ungrounded(terms, pages(document))
    got = decide(terms, problems, payments(case.id), set(case.seen)).as_dict()
    assert got["status"] == case.status, got["reason"]
    if case.amount:
        assert (got["amount"], got["currency"]) == (case.amount, case.currency)


@pytest.mark.parametrize("change, problem", [
    (dict(amount_text="9,999.00", amount_quote="Total amount due: EUR 9,999.00"), "not on page"),
    (dict(amount_text="9,999.00"), "not in its own quote"),
    (dict(amount_page=7), "does not exist"),
    (dict(doc_number="INV-0000"), "document number"),
    (dict(signature_quote="Signed by: Somebody Else"), "signature"),
    (dict(discount_quote="50% discount if paid whenever."), "discount quote"),
])
def test_an_invented_fact_is_never_auto_matched(change, problem):
    document = doc("early-discount")
    terms = RulesReader().read(document).model_copy(update=change)
    problems = ungrounded(terms, pages(document))
    assert problem in "; ".join(problems)
    assert decide(terms, problems, payments("early-discount")).status == "review"


def test_scan_without_text_goes_to_review():
    terms = RulesReader().read(doc("paid-in-full"))
    assert decide(terms, ungrounded(terms, [""]), payments("paid-in-full")).status == "review"


@pytest.mark.parametrize("text, value", [("1.234,56", "1234.56"), ("1,234.56", "1234.56"), ("7'315.50", "7315.50"), ("12.480", "12480.00"),
                                         ("12 480,00", "12480.00"), ("980", "980.00")])
def test_amount_formats(text, value):
    assert str(parse_amount(text)) == value


def test_email_attachment_is_the_same_document(tmp_path):
    from evals.cases import write_samples
    write_samples(tmp_path)
    [from_mail] = FileSource(tmp_path / "RE-1012.eml").fetch()
    assert from_mail.data == pdf(BY_ID["skonto"])
    assert "billing@nordwind.example" in from_mail.source
    assert len(FileSource(tmp_path).fetch()) == 4


def test_mailbox_is_read_only(monkeypatch, tmp_path):
    from evals.cases import write_samples
    write_samples(tmp_path)
    calls = []

    class FakeBox:
        def __init__(self, host): ...
        def __enter__(self): return self
        def __exit__(self, *a): ...
        def login(self, *a): ...
        def select(self, folder, readonly): calls.append(readonly)
        def search(self, *a): return "OK", [b"1"]
        def fetch(self, n, what):
            calls.append(what)
            return "OK", [(b"", (tmp_path / "RE-1012.eml").read_bytes())]

    monkeypatch.setattr(sources.imaplib, "IMAP4_SSL", FakeBox)
    for key in ("IMAP_HOST", "IMAP_USER", "IMAP_PASSWORD"):
        monkeypatch.setenv(key, "x")
    assert [d.name for d in MailboxSource().fetch()] == ["RE-1012.pdf"]
    assert calls == [True, "(BODY.PEEK[])"]


def test_store_dedupes_reviews_and_exports(monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    store = Store(":memory:")
    first = Pipeline(RulesReader(), store).process(doc("provider-fee"), payments("provider-fee"))
    again = Pipeline(RulesReader(), store).process(doc("provider-fee"), payments("provider-fee"))
    assert first["id"] == again["id"] and first["status"] == "auto_match"
    held = Pipeline(RulesReader(), store).process(doc("partial-payment"), payments("partial-payment"))

    rows = list(csv.DictReader(io.StringIO(orders_csv(store.settled()))))
    assert list(rows[0]) == ORDERS_V1
    assert [(r["order_reference"], r["amount"]) for r in rows] == [("INV-1013", "1000.00")]  # received 985.75 + fee 14.25

    store.set_verdict(held["id"], "approved")
    store.set_verdict(first["id"], "wrong")
    assert [r["order_reference"] for r in csv.DictReader(io.StringIO(orders_csv(store.settled())))] == ["INV-1017"]


def test_same_invoice_in_a_new_file_is_rejected(monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    store = Store(":memory:")
    original = doc("paid-in-full")
    Pipeline(RulesReader(), store).process(original, payments("paid-in-full"))
    copy = Document("copy.pdf", original.data + b"\n% resent")
    assert Pipeline(RulesReader(), store).process(copy, payments("paid-in-full"))["status"] == "reject"


@pytest.mark.parametrize("case, answer", [("not-paid-yet", "can_pay"), ("paid-in-full", "do_not_pay"), ("blank-signature", "do_not_pay"),
                                          ("draft", "do_not_pay"), ("partial-payment", "check"), ("missing-reference", "check"), ("wrong-currency", "check")])
def test_advice_before_paying(case, answer):
    terms = truth(BY_ID[case])
    assert advice(decide(terms, [], payments(case)).as_dict())[0] == answer


def test_unverified_reading_is_never_payable():
    terms = truth(BY_ID["not-paid-yet"])
    assert advice(decide(terms, ["amount quote not found"], payments("not-paid-yet")).as_dict())[0] == "check"


def test_watch_notifies_once_and_check_sees_new_payments(monkeypatch, tmp_path):
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    sent, store, inbox, paid = [], Store(":memory:"), tmp_path / "inbox", tmp_path / "payments.csv"
    inbox.mkdir()
    (inbox / "bill.pdf").write_bytes(pdf(BY_ID["not-paid-yet"]))
    (inbox / "letter.pdf").write_bytes(pdf(BY_ID["not-a-bill"]))
    paid.write_text(payments_csv(BY_ID["not-paid-yet"].payments))

    class Broken:
        def send(self, text): raise OSError("down")

    class Recorder:
        def send(self, text): sent.append(text)

    watcher = Watcher(FileSource(inbox), paid, Pipeline(RulesReader(), store), [Broken(), Recorder()])
    assert [watcher.once(), watcher.once()] == [2, 0]
    assert sent == ["Can be paid: INV-1022, EUR 910.00 - signed, and no payment found yet"]
    later = payments("not-paid-yet") + [{**payments("paid-in-full")[0], "order_reference": "INV-1022", "amount": money("910.00")}]
    assert check("inv 1022", later, store).startswith("Do not pay: INV-1022")
    assert check("INV-404", later, store).startswith("Check first")
