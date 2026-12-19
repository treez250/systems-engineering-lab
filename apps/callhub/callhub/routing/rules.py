"""Load routing rules from a JSON file and reload them when the file changes.

STARTER VERSION: a new file is trusted as soon as it parses. There is no check
that a pattern is safe or fast. Module 07 (Cloudflare: incidents) is about what
that costs, and has you build `routing/validate.py`.
"""

from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Rule:
    name: str
    pattern: re.Pattern[str]
    queue: str


@dataclass(frozen=True)
class RuleSet:
    version: int
    rules: tuple[Rule, ...]
    default_queue: str

    def route(self, destination: str) -> str:
        for rule in self.rules:
            if rule.pattern.search(destination):
                return rule.queue
        return self.default_queue


def parse(raw: dict) -> RuleSet:
    rules = tuple(Rule(r["name"], re.compile(r["pattern"]), r["queue"]) for r in raw.get("rules", []))
    return RuleSet(int(raw.get("version", 0)), rules, raw.get("default_queue", "general"))


EMPTY = RuleSet(0, (), "general")


class RoutingTable:
    """Holds the active RuleSet. Checks the file for changes at most every `check_seconds`."""

    def __init__(self, path: Path, check_seconds: float = 1.0):
        self.path = Path(path)
        self.check_seconds = check_seconds
        self._lock = threading.Lock()
        self._active = EMPTY
        self._mtime = None
        self._checked_at = 0.0
        self.last_error: str | None = None
        self.reload()

    @property
    def active(self) -> RuleSet:
        return self._active

    def reload(self) -> None:
        try:
            mtime = self.path.stat().st_mtime
        except FileNotFoundError:
            return
        if mtime == self._mtime:
            return
        try:
            ruleset = parse(json.loads(self.path.read_text()))
        except (ValueError, KeyError, re.error) as exc:
            self.last_error = f"{type(exc).__name__}: {exc}"
            self._mtime = mtime
            return
        with self._lock:
            self._active = ruleset
            self._mtime = mtime
            self.last_error = None

    def route(self, destination: str) -> str:
        now = time.monotonic()
        if now - self._checked_at >= self.check_seconds:
            self._checked_at = now
            self.reload()
        return self._active.route(destination)
