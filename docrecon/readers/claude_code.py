# Sends the PDF's text through your own Claude Code login, for local testing without an API key.
import json
import os
import subprocess
import tempfile

from ..models import Document, Terms
from ..pdf import pages
from .base import PROMPT

MODEL = os.environ.get("DOCRECON_MODEL", "claude-opus-5-6")


class ClaudeCodeReader:
    name = "claude-code"

    def read(self, doc: Document) -> Terms:
        text = "\n\n".join(f'<page number="{n}">\n{page}\n</page>' for n, page in enumerate(pages(doc), 1))
        command = ["claude", "-p", "--model", MODEL, "--effort", "medium", "--system-prompt", PROMPT, "--output-format", "json",
                   "--json-schema", json.dumps(Terms.model_json_schema()),
                   # The document is untrusted, so this session gets no tools, settings, MCP servers or history.
                   "--tools", "", "--safe-mode", "--strict-mcp-config", "--no-session-persistence"]
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}  # use the login, never a key
        with tempfile.TemporaryDirectory() as empty:
            done = subprocess.run(command, input=f"<document>\n{text}\n</document>", capture_output=True, text=True, timeout=300, cwd=empty, env=env)
        try:
            reply = json.loads(done.stdout)
        except json.JSONDecodeError:
            raise RuntimeError(f"claude failed: {(done.stderr or done.stdout)[-300:]}") from None
        if reply.get("is_error") or not reply.get("structured_output"):
            raise RuntimeError(f"no usable extraction: {str(reply.get('result'))[:300]}")
        return Terms(**reply["structured_output"])
