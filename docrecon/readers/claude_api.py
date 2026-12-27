# Sends the PDF to the Claude API.
import base64
import os

import anthropic

from ..models import Document, Terms
from .base import PROMPT

MODEL = os.environ.get("DOCRECON_MODEL", "claude-opus-5-6")


class ClaudeApiReader:
    name = "claude"

    def read(self, doc: Document) -> Terms:
        pdf = {"type": "base64", "media_type": "application/pdf", "data": base64.standard_b64encode(doc.data).decode()}
        response = anthropic.Anthropic().beta.messages.parse(
            model=MODEL,
            max_tokens=16000,
            output_config={"effort": "medium"},
            # If a safety classifier declines a document, the API retries it on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": [{"type": "document", "source": pdf}, {"type": "text", "text": PROMPT}]}],
            output_format=Terms,
        )
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise RuntimeError(f"no usable extraction: {response.stop_reason}")
        return response.parsed_output
