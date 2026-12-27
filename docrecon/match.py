# Compare what was agreed with what arrived. Plain code: no model takes part in this decision.
import csv
import io
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from .models import Decision, Terms, money, parse_amount


# Rows named like Payrails' Orders Report, plus `fee`: what the provider kept before paying out.
# `amount` is the money received, so the gross capture is amount + fee.
def read_payments(text: str) -> list[dict]:
    rows = []
    for row in csv.DictReader(io.StringIO(text)):
        rows.append({**row, "amount": money(row["amount"]), "fee": money(row.get("fee") or 0),
                     "day": datetime.fromisoformat(row["created_at"]).date()})
    return rows


def same_ref(a: str, b: str) -> bool:
    clean = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())  # noqa: E731
    return bool(clean(a)) and clean(a) == clean(b)


def discount_deadline(terms: Terms) -> date | None:
    try:
        return date.fromisoformat(terms.issue_date) + timedelta(days=terms.discount_days)
    except ValueError:
        return None


def decide(terms: Terms, problems: list[str], payments: list[dict], seen: set[str] = frozenset()) -> Decision:
    agreed = parse_amount(terms.amount_text)
    base = dict(agreed=agreed, currency=terms.currency)

    def review(reason, **more):
        return Decision("review", reason, **base, **more)

    if terms.doc_type == "other":
        return Decision("reject", "Not an invoice or contract", **base)
    if not terms.signed:
        return Decision("reject", "The document is not signed", **base)
    if any(same_ref(terms.doc_number, s) for s in seen):
        return Decision("reject", f"{terms.doc_number} was already matched", **base)
    if problems:
        return review("Extraction can't be trusted: " + "; ".join(problems))
    if not terms.currency:
        return review("The document does not state a currency")

    mine = [p for p in payments if same_ref(p["order_reference"], terms.doc_number)]
    if not mine:
        similar = [p["provider_reference"] for p in payments
                   if p["type"] == "capture" and p["currency"] == terms.currency and p["amount"] + p["fee"] == agreed]
        if similar:
            return review("A payment has this amount but not this reference", payment_refs=similar)
        return review("No payment found yet", received=money(0), open_amount=agreed)

    refs = [p["provider_reference"] for p in mine]
    if any(p["currency"] != terms.currency for p in mine):
        paid_in = ", ".join(sorted({p["currency"] for p in mine}))
        return review(f"Agreed in {terms.currency} but paid in {paid_in}", payment_refs=refs)

    captures = [p for p in mine if p["type"] == "capture"]
    received = sum((p["amount"] for p in captures), money(0))
    fees = sum((p["fee"] for p in captures), money(0))
    explained = [("Provider fee", fees)] if fees else []
    gap = agreed - received - fees
    facts = dict(received=received, payment_refs=refs, explained=explained)

    if any(p["type"] != "capture" for p in mine):
        kinds = ", ".join(sorted({p["type"] for p in mine} - {"capture"}))
        return review(f"There is a {kinds} on this order", open_amount=gap, **facts)

    if gap > 0 and terms.discount_percent:
        try:
            discount = money(agreed * Decimal(terms.discount_percent) / 100)
        except InvalidOperation:
            return review("The discount can't be read", open_amount=gap, **facts)
        deadline = discount_deadline(terms)
        if gap == discount:
            if deadline is None or max(p["day"] for p in captures) > deadline:
                return review(f"The {terms.discount_percent}% discount was taken after its deadline", open_amount=gap, **facts)
            explained.append((f"{terms.discount_percent}% early-payment discount", discount))
            gap = money(0)

    if gap > 0:
        return review("Part of the agreed amount is still open", open_amount=gap, **facts)
    if gap < 0:
        return review("More was paid than agreed", open_amount=gap, **facts)
    how = " and ".join(label for label, _ in explained)
    return Decision("auto_match", f"The gap is fully explained by: {how}" if how else "Paid in full",
                    **base, open_amount=gap, **facts)
