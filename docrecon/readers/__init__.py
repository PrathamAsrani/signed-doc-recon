# To add a reader, write a class with `name` and `read`, and list it here. Nothing else changes.
import os
import shutil

from .base import Reader
from .claude_api import ClaudeApiReader
from .claude_code import ClaudeCodeReader
from .gemini import GeminiReader
from .rules import RulesReader

READERS = {r.name: r for r in (ClaudeApiReader, GeminiReader, ClaudeCodeReader, RulesReader)}


def create_reader(name: str) -> Reader:
    return READERS[name]()


# The first reader that can run on this machine. Gemini is only used when asked for, because its eval has not been run yet.
def default_reader() -> str:
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "claude"
    return "claude-code" if shutil.which("claude") else "rules"
