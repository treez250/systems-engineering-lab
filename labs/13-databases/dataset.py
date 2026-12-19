"""Build the module 13 dataset: synthetic calls, transcripts and a who-called-whom graph.

Everything is made up and deterministic (same seed, same data). Nothing is a real person or number.

Usage:  python3 labs/13-databases/dataset.py            # writes var/lab13.db (about 15 MB)
        python3 labs/13-databases/dataset.py --calls 100000
"""

from __future__ import annotations

import argparse
import random
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = ROOT / "var" / "lab13.db"

# Each phrase belongs to one intent. Only "refund" phrases contain the word refund, and
# only "cancel" phrases contain the word cancel, so keyword results are easy to check.
PHRASES = {
    "refund": ["i want a refund for last month", "please process a refund today", "can i get my money back",
               "i would like my money returned", "please reimburse the double charge"],
    "cancel": ["i want to cancel my plan", "please cancel the subscription", "close my account please"],
    "billing": ["question about my invoice", "why is my bill higher this month"],
    "tech": ["the app keeps crashing on my phone", "i cannot hear the other person on calls"],
    "sales": ["i want to upgrade to the bigger plan", "how much do extra seats cost"],
}
FILLER = ["hello", "thanks for calling", "one moment please", "let me check that for you", "is there anything else",
          "have a good day", "sure", "okay"]
QUEUES = ["support", "billing", "sales", "general"]
TENANTS = [f"tenant-{i:03d}" for i in range(1, 41)]
DAY = 86400
START = 1_767_225_600  # 2026-01-01T00:00:00Z


def build(path: Path = DEFAULT_DB, calls: int = 40_000, numbers: int = 5_000, edges: int = 25_000, seed: int = 13) -> Path:
    rng = random.Random(seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE calls (id INTEGER PRIMARY KEY, tenant TEXT, queue TEXT, caller TEXT, created_at INTEGER,
                            duration_seconds INTEGER, transcript TEXT);
        CREATE TABLE labels (call_id INTEGER, intent TEXT, phrase TEXT);
        CREATE TABLE contacts (a TEXT, b TEXT);
        CREATE TABLE sessions (key TEXT PRIMARY KEY, value TEXT, expires_at REAL);
        CREATE INDEX contacts_a ON contacts (a);
        CREATE INDEX labels_call ON labels (call_id);
    """)
    phone = lambda i: f"+1555{i:07d}"  # noqa: E731
    rows, labels = [], []
    intents = list(PHRASES)
    for i in range(1, calls + 1):
        chosen = rng.sample(intents, k=1 if rng.random() < 0.8 else 2)
        parts = [rng.choice(FILLER)]
        for intent in chosen:
            phrase = rng.choice(PHRASES[intent])
            parts.append(phrase)
            labels.append((i, intent, phrase))
        parts.append(rng.choice(FILLER))
        created = START + rng.randrange(60 * DAY)
        rows.append((i, rng.choice(TENANTS), rng.choice(QUEUES), phone(rng.randrange(numbers)), created,
                     rng.randrange(5, 1200), ". ".join(parts)))
    conn.executemany("INSERT INTO calls VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
    conn.executemany("INSERT INTO labels VALUES (?, ?, ?)", labels)
    pairs = set()
    while len(pairs) < edges:
        a, b = rng.randrange(numbers), rng.randrange(numbers)
        if a != b:
            pairs.add((phone(a), phone(b)))
    conn.executemany("INSERT INTO contacts VALUES (?, ?)", sorted(pairs))
    conn.executemany("INSERT INTO sessions VALUES (?, ?, ?)",
                     [(f"sess-{i}", f"user-{i % 997}", START + DAY) for i in range(20_000)])
    conn.commit()
    conn.close()
    return path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--calls", type=int, default=40_000)
    parser.add_argument("--db", default=str(DEFAULT_DB))
    args = parser.parse_args()
    path = build(Path(args.db), args.calls)
    print(f"wrote {path} ({path.stat().st_size / 1e6:.1f} MB): {args.calls:,} calls, 5,000 numbers, 25,000 contacts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
