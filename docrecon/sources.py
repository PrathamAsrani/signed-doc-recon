# Get PDFs in: an uploaded file, a saved email, a folder of either, or a mailbox over IMAP.
import email
import email.policy
import imaplib
import os
from pathlib import Path
from typing import Protocol

from .models import Document


# Every PDF attached to one email.
def from_email(raw: bytes) -> list[Document]:
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    source = f"email from {msg.get('From', 'unknown')}: {msg.get('Subject', '(no subject)')}"
    return [Document(part.get_filename() or "attachment.pdf", part.get_payload(decode=True), source)
            for part in msg.walk()
            if part.get_content_type() == "application/pdf" or (part.get_filename() or "").lower().endswith(".pdf")]


def from_bytes(name: str, data: bytes) -> list[Document]:
    return from_email(data) if name.lower().endswith(".eml") else [Document(name, data)]


class Source(Protocol):
    def fetch(self) -> list[Document]: ...


class FileSource:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def fetch(self) -> list[Document]:
        files = [self.path]
        if self.path.is_dir():
            files = sorted(p for p in self.path.iterdir() if p.suffix.lower() in (".pdf", ".eml"))
        return [doc for f in files for doc in from_bytes(f.name, f.read_bytes())]


# PDFs from the newest unread emails. Read-only: messages are not marked as read, moved or deleted.
class MailboxSource:
    def __init__(self, limit: int = 20):
        self.limit = limit

    def fetch(self) -> list[Document]:
        host, user, password = (os.environ.get(k, "") for k in ("IMAP_HOST", "IMAP_USER", "IMAP_PASSWORD"))
        if not (host and user and password):
            raise RuntimeError("Set IMAP_HOST, IMAP_USER and IMAP_PASSWORD in .env to read a mailbox.")
        docs = []
        with imaplib.IMAP4_SSL(host) as box:
            box.login(user, password)
            box.select(os.environ.get("IMAP_FOLDER") or "INBOX", readonly=True)
            _, found = box.search(None, "UNSEEN")
            for number in found[0].split()[-self.limit:]:
                _, parts = box.fetch(number, "(BODY.PEEK[])")
                docs += from_email(parts[0][1])
        return docs


def create_source(name: str) -> Source:
    return MailboxSource() if name == "mailbox" else FileSource(name)
