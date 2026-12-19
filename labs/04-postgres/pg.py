"""Run SQL through the psql command, so the lab needs no Python database driver.

Connection, in order of preference:
  1. LAB_PSQL and LAB_PG_DSN, if you set them
  2. your own psql, connecting to postgresql://lab:lab@127.0.0.1:55432/callhub_lab (the docker-compose database)
  3. the psql inside the lab container, if you have no psql of your own
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
if os.environ.get("LAB_PSQL"):
    PSQL = shlex.split(os.environ["LAB_PSQL"])
    DSN = os.environ.get("LAB_PG_DSN", "postgresql://lab:lab@127.0.0.1:55432/callhub_lab")
elif shutil.which("psql") or not shutil.which("docker"):
    PSQL = ["psql"]
    DSN = os.environ.get("LAB_PG_DSN", "postgresql://lab:lab@127.0.0.1:55432/callhub_lab")
else:  # no psql here: use the one inside the lab container
    PSQL = ["docker", "compose", "-f", str(HERE / "docker-compose.yml"), "exec", "-T", "db", "psql"]
    DSN = os.environ.get("LAB_PG_DSN", "postgresql://lab:lab@localhost:5432/callhub_lab")


def run(sql: str, timeout: float = 120) -> str:
    result = subprocess.run([*PSQL, DSN, "-X", "-q", "-A", "-t", "-v", "ON_ERROR_STOP=1", "-c", sql],
                            capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "psql failed")
    return result.stdout.strip()


def available() -> tuple[bool, str]:
    try:
        run("SELECT 1", timeout=10)
        count = int(run("SELECT count(*) FROM call_sessions", timeout=30))
        return (count > 0, "ok" if count else "call_sessions is empty: run seed.sql")
    except FileNotFoundError:
        return False, f"{PSQL[0]} not found"
    except Exception as exc:
        return False, str(exc).splitlines()[0]


def queries(path: Path = HERE / "queries.sql") -> dict[str, str]:
    """Split queries.sql into {"Q1": "SELECT ...", ...} using the "-- Qn" comment lines."""
    found: dict[str, str] = {}
    current = None
    for line in path.read_text().splitlines():
        marker = re.match(r"--\s*(Q\d+)\b", line)
        if marker:
            current = marker.group(1)
            found[current] = ""
        elif current and not line.startswith("--"):
            found[current] += line + "\n"
    return {k: v.strip().rstrip(";") for k, v in found.items() if v.strip()}


def explain_json(sql: str) -> dict:
    return json.loads(run(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}"))[0]


def explain_text(sql: str) -> str:
    return run(f"EXPLAIN (ANALYZE, BUFFERS) {sql}")


def nodes(plan: dict) -> list[dict]:
    """Every node in a plan tree, top first."""
    out = [plan]
    for child in plan.get("Plans", []):
        out.extend(nodes(child))
    return out


def describe(plan: dict) -> str:
    parts = []
    for node in nodes(plan):
        label = node["Node Type"]
        if node.get("Index Name"):
            label += f" ({node['Index Name']})"
        elif node.get("Relation Name"):
            label += f" ({node['Relation Name']})"
        parts.append(label)
    return " > ".join(parts)


def buffers(plan: dict) -> int:
    return plan.get("Shared Hit Blocks", 0) + plan.get("Shared Read Blocks", 0)
