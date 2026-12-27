# Text of a PDF, page by page.
import io

from pypdf import PdfReader

from .models import Document


def pages(doc: Document) -> list[str]:
    return [page.extract_text() or "" for page in PdfReader(io.BytesIO(doc.data)).pages]
