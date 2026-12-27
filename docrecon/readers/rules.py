# A plain regex baseline: free, offline, and weak on purpose.
import re

from ..models import Document, Terms
from ..pdf import pages


class RulesReader:
    name = "rules"

    def read(self, doc: Document) -> Terms:
        number = r"(\d[\d.,' ]*\d)"
        found = dict(doc_type="other", doc_number="", currency="", amount_text="", amount_quote="", amount_page=1, signed=False,
                     signature_quote="", issue_date="", discount_percent="", discount_days=0, discount_quote="")
        for n, text in enumerate(pages(doc), 1):
            for line in text.splitlines():
                if m := re.search(r"\b(invoice|rechnung|contract|vertrag)\b", line, re.I):
                    if found["doc_type"] == "other":
                        found["doc_type"] = "invoice" if m[1].lower() in ("invoice", "rechnung") else "contract"
                if m := re.search(r"\b((?:INV|RE|CT|VT)-[\w-]+)", line):
                    found["doc_number"] = found["doc_number"] or m[1]
                if m := re.search(rf"(?:total|gesamtbetrag|amount due)\D*{number}", line, re.I):
                    found.update(amount_text=m[1], amount_quote=line.strip(), amount_page=n)
                    if c := re.search(r"EUR|USD|GBP|CHF|€|\$|£", line):
                        found["currency"] = {"€": "EUR", "$": "USD", "£": "GBP"}.get(c[0], c[0])
                if m := re.search(r"(?:signed by|unterschrieben von):?\s*\w+", line, re.I):
                    found.update(signed=True, signature_quote=line.strip())
                if m := re.search(r"(\d{4}-\d{2}-\d{2})", line):
                    found["issue_date"] = found["issue_date"] or m[1]
                if m := re.search(r"(\d+(?:[.,]\d+)?)\s?% (?:discount|skonto)\D*(\d+) (?:days|tagen)", line, re.I):
                    found.update(discount_percent=m[1].replace(",", "."), discount_days=int(m[2]), discount_quote=line.strip())
        return Terms(**found)
