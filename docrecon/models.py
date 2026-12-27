# The three things that move through the pipeline: a Document, its Terms, and a Decision.
import hashlib
import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import BaseModel, Field

CENT = Decimal("0.01")


@dataclass
class Document:
    name: str
    data: bytes
    source: str = "upload"  # upload, or the email it was attached to

    @property
    def sha(self) -> str:
        return hashlib.sha256(self.data).hexdigest()


# What the document says. Every fact that affects money comes with the text it was read from.
class Terms(BaseModel):
    doc_type: Literal["invoice", "contract", "other"]
    doc_number: str = Field(description="Invoice, contract or order number a payer would quote. Empty if none.")
    currency: str = Field(description="ISO 4217 code of the amount to pay, like EUR. Empty if not stated.")
    amount_text: str = Field(description="The final amount to pay, exactly as printed, digits and separators only, like 1.234,56")
    amount_quote: str = Field(description="The line or sentence containing amount_text, copied word for word")
    amount_page: int = Field(description="1-based page of amount_quote")
    signed: bool = Field(description="True only if a signature is filled in. A blank signature line, a draft or a request to sign is false.")
    signature_quote: str = Field(description="The filled-in signature text, copied word for word. Empty if unsigned or purely graphical.")
    issue_date: str = Field(description="Issue or signing date as YYYY-MM-DD. Empty if not stated.")
    discount_percent: str = Field(description="Early-payment discount (Skonto) percent, like 3 or 2.5. Empty if none.")
    discount_days: int = Field(description="Days after issue_date in which the discount applies. 0 if none.")
    discount_quote: str = Field(description="The sentence granting the discount, copied word for word. Empty if none.")


@dataclass
class Decision:
    status: Literal["auto_match", "review", "reject"]
    reason: str
    agreed: Decimal | None = None
    received: Decimal | None = None
    currency: str = ""
    explained: list[tuple[str, Decimal]] = field(default_factory=list)  # what closes the gap
    open_amount: Decimal | None = None  # what nothing explains
    payment_refs: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        text = lambda v: None if v is None else str(v)  # noqa: E731
        return {"status": self.status, "reason": self.reason, "amount": text(self.agreed), "currency": self.currency,
                "received": text(self.received), "explained": [[label, str(v)] for label, v in self.explained],
                "open_amount": text(self.open_amount), "payment_refs": self.payment_refs}


def money(value) -> Decimal:
    return Decimal(value).quantize(CENT, ROUND_HALF_UP)


# Turn a printed amount into a number: 1.234,56 and 1,234.56 and 1'234.56 are all 1234.56.
# The last separator is the decimal point only if one or two digits follow it.
def parse_amount(text: str) -> Decimal | None:
    digits = re.sub(r"[\s'’\u00a0\u202f]", "", text)
    if not re.fullmatch(r"\d[\d.,]*", digits):
        return None
    m = re.fullmatch(r"(.*?)(?:[.,](\d{1,2}))?", digits)
    whole = re.sub(r"[.,]", "", m[1])
    return money(f"{whole}.{m[2] or '0'}") if whole else None
