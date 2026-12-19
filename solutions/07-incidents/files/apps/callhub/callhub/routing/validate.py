"""Check a routing config before it goes live.

REFERENCE SOLUTION for module 07. Explanation: modules/07-incidents/solution.md

The speed check runs every pattern against nasty inputs in a SEPARATE process
with a time limit. A runaway regex cannot be interrupted inside the process
that runs it (Python's re module holds the interpreter until it finishes), but
a child process can always be killed.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys

QUEUE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
BUDGET_SECONDS = 1.0   # for all patterns together; a healthy config needs a few milliseconds

# Inputs built to make backtracking patterns blow up: long runs of one character
# class, followed by something that makes the match fail at the very end.
CORPUS = (
    [f"sip:{'a' * n}@pbx.example" for n in (8, 16, 24, 32)]
    + [f"sip:{'a1.' * n}@pbx.example" for n in (6, 12)]
    + [f"+{'1' * n}x" for n in (8, 15, 30)]
    + [f"queue:{'a' * n}!" for n in (16, 32)]
    + ["x" * 64, ""]
)

_CHILD = r"""
import json, re, sys, time
patterns = json.loads(sys.stdin.read())
corpus = json.loads(sys.argv[1])
for i, pattern in enumerate(patterns):
    print(i, flush=True)              # "now running pattern i": the parent reads this after a timeout
    compiled = re.compile(pattern)
    for text in corpus:
        compiled.search(text)
print("done", flush=True)
"""


def _slow_pattern(patterns: list[str]) -> int | None:
    """Index of the first pattern that blows the time budget, or None if all are fast."""
    if not patterns:
        return None
    child = subprocess.Popen([sys.executable, "-c", _CHILD, json.dumps(CORPUS)], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        out, _ = child.communicate(json.dumps(patterns), timeout=BUDGET_SECONDS)
    except subprocess.TimeoutExpired:
        child.kill()
        out, _ = child.communicate()
        started = [line for line in out.split() if line.isdigit()]
        return int(started[-1]) if started else 0
    return None


def problems(raw: dict) -> list[str]:
    found: list[str] = []
    if not isinstance(raw, dict):
        return ["the config must be a JSON object"]
    if not isinstance(raw.get("version"), int) or isinstance(raw.get("version"), bool) or raw["version"] < 1:
        found.append("version must be a positive whole number")
    if not QUEUE.match(str(raw.get("default_queue", "general"))):
        found.append(f"default_queue {raw.get('default_queue')!r} is not a valid queue name")
    rules = raw.get("rules")
    if not isinstance(rules, list):
        return found + ["rules must be a list"]

    seen: set[str] = set()
    compiled_ok: list[tuple[str, str]] = []
    for index, rule in enumerate(rules):
        if not isinstance(rule, dict) or not all(isinstance(rule.get(k), str) for k in ("name", "pattern", "queue")):
            found.append(f"rule {index + 1} needs string fields name, pattern and queue")
            continue
        name = rule["name"]
        if name in seen:
            found.append(f"rule name {name!r} is used twice")
        seen.add(name)
        if not QUEUE.match(rule["queue"]):
            found.append(f"rule {name!r}: queue {rule['queue']!r} is not a valid queue name")
        try:
            re.compile(rule["pattern"])
        except re.error as exc:
            found.append(f"rule {name!r}: pattern does not compile ({exc})")
            continue
        compiled_ok.append((name, rule["pattern"]))

    slow = _slow_pattern([pattern for _, pattern in compiled_ok])
    if slow is not None:
        name, pattern = compiled_ok[slow]
        found.append(f"rule {name!r}: pattern {pattern!r} is too slow on hostile input "
                     f"(over {BUDGET_SECONDS:.0f} s; catastrophic backtracking). Remove nested repetition such as (x+)+.")
    return found
