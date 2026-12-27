# Ways to tell a person about a bill. To add one, write a class with `send`.
import json
import os
import subprocess
import sys
import urllib.request
from typing import Protocol


class Notifier(Protocol):
    def send(self, text: str) -> None: ...


class ConsoleNotifier:
    def send(self, text: str) -> None:
        print(text, flush=True)


class MacNotifier:
    SCRIPT = 'on run argv\ndisplay notification (item 1 of argv) with title "Bill check"\nend run'

    def send(self, text: str) -> None:
        subprocess.run(["osascript", "-e", self.SCRIPT, text], capture_output=True, timeout=10)


# Slack, or anything that accepts {"text": ...}.
class WebhookNotifier:
    def __init__(self, url: str):
        self.url = url

    def send(self, text: str) -> None:
        request = urllib.request.Request(self.url, json.dumps({"text": text}).encode(), {"Content-Type": "application/json"})
        urllib.request.urlopen(request, timeout=10).close()


def default_notifiers() -> list[Notifier]:
    if url := os.environ.get("NOTIFY_WEBHOOK"):
        return [ConsoleNotifier(), WebhookNotifier(url)]
    return [ConsoleNotifier(), MacNotifier()] if sys.platform == "darwin" else [ConsoleNotifier()]
