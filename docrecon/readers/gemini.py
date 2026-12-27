# Sends the PDF to the Gemini API.
import base64
import os

from google import genai

from ..models import Document, Terms
from .base import PROMPT

MODEL = os.environ.get("DOCRECON_GEMINI_MODEL", "gemini-helium")


class GeminiReader:
    name = "gemini"

    def read(self, doc: Document) -> Terms:
        client = genai.Client()  # reads GEMINI_API_KEY; keep the reference, a dropped client closes its connection
        reply = client.interactions.create(
            model=MODEL,
            input=[{"type": "document", "data": base64.b64encode(doc.data).decode(), "mime_type": "application/pdf"}, {"type": "text", "text": PROMPT}],
            response_format={"type": "text", "mime_type": "application/json", "schema": Terms.model_json_schema()},
            store=False,
        )
        return Terms.model_validate_json(reply.output_text)
