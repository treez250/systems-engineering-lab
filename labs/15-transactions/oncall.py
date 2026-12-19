#!/usr/bin/env python3
"""Write skew on real PostgreSQL: two on-call agents both go off call at the same moment.

Rule: at least one agent must stay on call. Each transaction checks the rule, then takes its own agent off.
Under REPEATABLE READ both checks see two agents on call, both commit, and nobody is left.
Under SERIALIZABLE, PostgreSQL notices and fails one of them.

Needs PostgreSQL: module 4's lab database (docker compose), or your own (Azure stage in the lab).
Usage:  python3 labs/15-transactions/oncall.py
        python3 labs/15-transactions/oncall.py --fix labs/15-transactions/oncall_fix.sql   # the challenge
"""

from __future__ import annotations

import argparse
import os
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
COMPOSE = ROOT / "labs" / "04-postgres" / "docker-compose.yml"

SETUP = """DROP TABLE IF EXISTS agents;
CREATE TABLE agents (name text PRIMARY KEY, on_call boolean NOT NULL);
INSERT INTO agents VALUES ('alice', true), ('bob', true);"""

NAIVE = """SELECT count(*) FROM agents WHERE on_call;
-- the app sees 2, decides it is safe, and goes off call:
UPDATE agents SET on_call = false WHERE name = :'me';"""


def psql_command() -> tuple[list[str], str]:
    dsn = os.environ.get("LAB_PG_DSN")
    if os.environ.get("LAB_PSQL"):
        return shlex.split(os.environ["LAB_PSQL"]), dsn or "postgresql://lab:lab@127.0.0.1:55432/callhub_lab"
    if shutil.which("psql") or not shutil.which("docker"):
        return ["psql"], dsn or "postgresql://lab:lab@127.0.0.1:55432/callhub_lab"
    return ["docker", "compose", "-f", str(COMPOSE), "exec", "-T", "db", "psql"], dsn or "postgresql://lab:lab@localhost:5432/callhub_lab"


def run(level: str, body: str) -> dict:
    cmd, dsn = psql_command()
    base = [*cmd, dsn, "-X", "-q", "-A", "-t"]
    subprocess.run(base + ["-v", "ON_ERROR_STOP=1", "-c", SETUP], check=True, capture_output=True, text=True, timeout=30)
    sessions = []
    for me in ("alice", "bob"):
        p = subprocess.Popen(base + ["-v", f"me={me}"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True)
        sessions.append(p)

    def send(p, text: str) -> None:
        p.stdin.write(text + "\n")
        p.stdin.flush()
        time.sleep(0.4)          # let this step finish before the other session's next step

    for p in sessions:
        send(p, f"BEGIN ISOLATION LEVEL {level};")
    code = "\n".join(line for line in body.splitlines() if not line.strip().startswith("--"))
    statements = [s.strip() + ";" for s in code.split(";") if s.strip()]
    for statement in statements:     # both sessions run each step before either moves on: the race
        for p in sessions:
            send(p, statement)
    outputs = []
    for p in sessions:
        send(p, "COMMIT;")
        out, _ = p.communicate(timeout=30)
        outputs.append(out)
    left = subprocess.run(base + ["-c", "SELECT count(*) FROM agents WHERE on_call"], capture_output=True, text=True,
                          check=True, timeout=30).stdout.strip()
    failed = sum("could not serialize" in o or "deadlock" in o for o in outputs)
    return {"level": level, "on_call_after": int(left), "transactions_failed": failed}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fix", help="a SQL file to run instead of the naive check-then-update")
    args = parser.parse_args()
    body = Path(args.fix).read_text() if args.fix else NAIVE
    try:
        results = [run(level, body) for level in ("READ COMMITTED", "REPEATABLE READ", "SERIALIZABLE")]
    except (FileNotFoundError, subprocess.CalledProcessError) as exc:
        print(f"Cannot reach PostgreSQL ({exc}). Start module 4's database, or set LAB_PG_DSN. See the module 15 lab.")
        return 1
    print(f"{'isolation level':18}{'on call after':>15}{'transactions failed':>21}   (the rule: at least 1 on call)")
    for r in results:
        verdict = "rule broken" if r["on_call_after"] < 1 else "rule held"
        print(f"{r['level']:18}{r['on_call_after']:>15}{r['transactions_failed']:>21}   {verdict}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
