# Checks that every quoted fact is really in the document.
import re

from .models import Terms, parse_amount


# Reasons not to trust a reading. Runs on every document, in evals and in production.
def ungrounded(terms: Terms, page_texts: list[str]) -> list[str]:
    flat = lambda s: re.sub(r"\s+", "", s).lower()  # noqa: E731  (PDF text often loses or adds spaces)
    everything = flat("".join(page_texts))
    if not everything:
        return ["the PDF has no text layer, so quotes can't be checked"]
    problems = []
    if parse_amount(terms.amount_text) is None:
        problems.append("no readable amount")
    elif flat(terms.amount_text) not in flat(terms.amount_quote):
        problems.append("the amount is not in its own quote")
    if not 1 <= terms.amount_page <= len(page_texts):
        problems.append(f"page {terms.amount_page} does not exist")
    elif flat(terms.amount_quote) not in flat(page_texts[terms.amount_page - 1]):
        problems.append(f"the amount quote is not on page {terms.amount_page}")
    if terms.doc_number and flat(terms.doc_number) not in everything:
        problems.append("the document number is not in the document")
    if terms.signed and (not terms.signature_quote or flat(terms.signature_quote) not in everything):
        problems.append("the signature can't be confirmed from the text")
    if terms.discount_percent and (not terms.discount_quote or flat(terms.discount_quote) not in everything):
        problems.append("the discount quote is not in the document")
    return problems
