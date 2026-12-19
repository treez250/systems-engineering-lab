"""Settings come from environment variables, with safe local defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
VAR = ROOT / "var"


def _float(env: dict[str, str], name: str, default: float) -> float:
    raw = env.get(name)
    return float(raw) if raw not in (None, "") else default


def _int(env: dict[str, str], name: str, default: int) -> int:
    raw = env.get(name)
    return int(raw) if raw not in (None, "") else default


@dataclass(frozen=True)
class Settings:
    db_path: Path
    host: str
    port: int
    log_path: Path | None
    routing_path: Path
    provider_url: str | None
    workers: bool
    idempotency_ttl_seconds: int
    fault: str | None
    fault_rate: float
    dest_write_mode: str
    dest_read_mode: str
    debug_endpoints: bool
    webhook_lease_seconds: float

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None, **overrides) -> "Settings":
        env = dict(os.environ if env is None else env)
        log = env.get("CALLHUB_LOG_PATH", str(VAR / "logs" / "access.jsonl"))
        settings = cls(
            db_path=Path(env.get("CALLHUB_DB_PATH", str(VAR / "callhub.db"))),
            host=env.get("CALLHUB_HOST", "127.0.0.1"),
            port=_int(env, "CALLHUB_PORT", 8080),
            log_path=Path(log) if log else None,
            routing_path=Path(env.get("CALLHUB_ROUTING_PATH", str(ROOT / "config" / "routing.json"))),
            provider_url=env.get("CALLHUB_PROVIDER_URL") or None,
            workers=env.get("CALLHUB_WORKERS", "1") != "0",
            idempotency_ttl_seconds=_int(env, "CALLHUB_IDEMPOTENCY_TTL_SECONDS", 24 * 3600),
            fault=env.get("CALLHUB_FAULT") or None,
            fault_rate=_float(env, "CALLHUB_FAULT_RATE", 0.0),
            dest_write_mode=env.get("CALLHUB_DEST_WRITE", "old"),
            dest_read_mode=env.get("CALLHUB_DEST_READ", "old"),
            debug_endpoints=env.get("CALLHUB_DEBUG", "1") == "1",
            webhook_lease_seconds=_float(env, "CALLHUB_WEBHOOK_LEASE_SECONDS", 30.0),
        )
        if overrides:
            settings = cls(**{**settings.__dict__, **overrides})
        return settings
