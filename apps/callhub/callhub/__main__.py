"""python -m callhub <command>

  serve    run the API and background workers
  migrate  apply database migrations
  seed     create the two demo tenants (local test keys only)
  sweep    delete expired idempotency keys
"""

from __future__ import annotations

import argparse
import sys

from .platform.config import Settings
from .platform.db import Database

DEMO_TENANTS = [
    ("demo-company", "Demo Company", "sk_test_demo_company_local_only"),
    ("other-company", "Other Company", "sk_test_other_company_local_only"),
]


def seed(db: Database) -> None:
    from .tenants.public import create_tenant, get_tenant

    with db.transaction() as conn:
        for tenant_id, name, key in DEMO_TENANTS:
            if get_tenant(conn, tenant_id) is None:
                create_tenant(conn, tenant_id, name, key)
                print(f"created tenant {tenant_id:14}  API key: {key}")
            else:
                print(f"tenant {tenant_id:14} already exists  API key: {key}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="callhub")
    sub = parser.add_subparsers(dest="command", required=True)
    serve_cmd = sub.add_parser("serve")
    serve_cmd.add_argument("--port", type=int)
    serve_cmd.add_argument("--host")
    serve_cmd.add_argument("--no-workers", action="store_true")
    sub.add_parser("migrate")
    sub.add_parser("seed")
    sub.add_parser("sweep")
    args = parser.parse_args(argv)

    overrides = {}
    if getattr(args, "port", None) is not None:
        overrides["port"] = args.port
    if getattr(args, "host", None):
        overrides["host"] = args.host
    if getattr(args, "no_workers", False):
        overrides["workers"] = False
    settings = Settings.from_env(**overrides)

    if args.command == "serve":
        from .app import serve
        serve(settings)
    elif args.command == "migrate":
        applied = Database(settings.db_path).migrate()
        print("applied: " + (", ".join(applied) if applied else "nothing new"))
    elif args.command == "seed":
        db = Database(settings.db_path)
        db.migrate()
        seed(db)
    elif args.command == "sweep":
        from .platform.idempotency import sweep_expired
        print(f"removed {sweep_expired(Database(settings.db_path))} expired keys")
    return 0


if __name__ == "__main__":
    sys.exit(main())
