# Turns a decision into an answer for whoever is about to pay. It never pays anything.
from .match import decide
from .models import Terms

LABEL = {"can_pay": "Can be paid", "do_not_pay": "Do not pay", "check": "Check first"}


def advice(decision: dict) -> tuple[str, str]:
    if decision["status"] == "auto_match":
        return "do_not_pay", "already paid"
    if decision["status"] == "reject":
        return "do_not_pay", decision["reason"]
    if decision["received"] == "0.00" and not decision["payment_refs"]:
        return "can_pay", "signed, and no payment found yet"
    return "check", decision["reason"]


def message(row: dict, decision: dict | None = None) -> str:
    d = decision or row["decision"]
    answer, why = advice(d)
    return f"{LABEL[answer]}: {row['doc_number'] or row['name']}, {d['currency']} {d['amount'] or '(no amount)'} - {why}"


# While paying: ask again about a bill that was already read, using today's payments. No model call.
def check(number: str, payments: list[dict], store) -> str:
    row = store.find(number)
    if not row:
        return f"Check first: {number} - no such bill has been read"
    d = decide(Terms(**row["terms"]), row["problems"], payments, store.matched_numbers(except_id=row["id"]))
    return message(row, d.as_dict())
