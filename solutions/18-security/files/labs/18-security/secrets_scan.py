"""Find secrets that were committed by mistake.

REFERENCE SOLUTION for the module 18 challenge.

Report a finding for each line that contains:
  * an AWS access key id: AKIA followed by 16 upper-case letters or digits
  * a private key block: -----BEGIN ... PRIVATE KEY-----
  * an assignment to a secret-sounding name (password, secret, token, api_key, connection_string,
    case-insensitive) with a quoted value of 12+ characters whose Shannon entropy is at least 3.5 bits
    per character. Low-entropy values such as "changeme_changeme" are placeholders: ignore them.
Skip files larger than 1 MB and anything under .git/, var/ or node_modules/.
Return findings as (relative path, line number, kind) tuples, sorted.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path


def entropy(text: str) -> float:
    """Shannon entropy in bits per character. Provided."""
    counts = Counter(text)
    return -sum(n / len(text) * math.log2(n / len(text)) for n in counts.values()) if text else 0.0


AWS_KEY = re.compile(r"\bAKIA[0-9A-Z]{16}\b")
PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
ASSIGNMENT = re.compile(r"(?i)\b[\w.-]*(password|secret|token|api_key|apikey|connection_string)[\w.-]*\s*[:=]\s*[\"']([^\"']{12,})[\"']")
SKIP_DIRS = {".git", "var", "node_modules", "__pycache__"}


def scan(root: str | Path) -> list[tuple[str, int, str]]:
    root = Path(root)
    findings = []
    for path in root.rglob("*"):
        if not path.is_file() or SKIP_DIRS & set(path.relative_to(root).parts) or path.stat().st_size > 1_000_000:
            continue
        try:
            text = path.read_text()
        except (UnicodeDecodeError, OSError):
            continue                                       # binary files
        rel = path.relative_to(root).as_posix()
        for number, line in enumerate(text.splitlines(), 1):
            if AWS_KEY.search(line):
                findings.append((rel, number, "aws-access-key"))
            if PRIVATE_KEY.search(line):
                findings.append((rel, number, "private-key"))
            for match in ASSIGNMENT.finditer(line):
                if entropy(match.group(2)) >= 3.5:
                    findings.append((rel, number, "high-entropy-secret"))
    return sorted(findings)
