-- CallHub schema, version 1.
-- Each feature module owns its tables. Other modules must not query them directly.

-- tenants module
CREATE TABLE tenants (
    id              TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    api_key_hash    TEXT NOT NULL UNIQUE,     -- sha256 of the API key; the key itself is never stored
    webhook_url     TEXT,
    webhook_secret  TEXT,
    created_at      TEXT NOT NULL
);

-- calls module
CREATE TABLE call_sessions (
    id                TEXT PRIMARY KEY,
    tenant_id         TEXT NOT NULL REFERENCES tenants(id),
    destination       TEXT NOT NULL,           -- "queue:sales", "+15551234567" or "sip:alice@example.com"
    routed_queue      TEXT,
    status            TEXT NOT NULL,
    provider_call_id  TEXT,
    metadata          TEXT NOT NULL DEFAULT '{}',
    created_at        TEXT NOT NULL,
    updated_at        TEXT NOT NULL,
    answered_at       TEXT,
    ended_at          TEXT,
    duration_seconds  INTEGER
);
CREATE INDEX call_sessions_tenant_id_id ON call_sessions (tenant_id, id);
CREATE INDEX call_sessions_status_created ON call_sessions (status, created_at);

CREATE TABLE call_transitions (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    call_session_id  TEXT NOT NULL REFERENCES call_sessions(id),
    from_status      TEXT,
    to_status        TEXT NOT NULL,
    created_at       TEXT NOT NULL
);

-- platform: idempotency keys (module 01 fills in the logic that uses this table)
CREATE TABLE idempotency_keys (
    tenant_id        TEXT NOT NULL,
    key              TEXT NOT NULL,
    request_hash     TEXT NOT NULL,
    status           TEXT NOT NULL,            -- in_progress | completed
    response_status  INTEGER,
    response_body    TEXT,
    locked_at        REAL NOT NULL,            -- epoch seconds when a request claimed the key
    created_at       REAL NOT NULL,
    expires_at       REAL NOT NULL,
    PRIMARY KEY (tenant_id, key)
);
CREATE INDEX idempotency_keys_expires ON idempotency_keys (expires_at);

-- notifications module: transactional outbox and webhook deliveries
CREATE TABLE events (
    id          TEXT PRIMARY KEY,
    tenant_id   TEXT NOT NULL,
    type        TEXT NOT NULL,
    payload     TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE INDEX events_tenant_id ON events (tenant_id, id);

CREATE TABLE webhook_deliveries (
    id               TEXT PRIMARY KEY,
    event_id         TEXT NOT NULL REFERENCES events(id),
    tenant_id        TEXT NOT NULL,
    url              TEXT NOT NULL,
    status           TEXT NOT NULL,           -- pending | succeeded | dead
    attempts         INTEGER NOT NULL DEFAULT 0,
    next_attempt_at  REAL NOT NULL,
    last_status_code INTEGER,
    last_error       TEXT,
    created_at       REAL NOT NULL,
    delivered_at     REAL
);
CREATE INDEX webhook_deliveries_due ON webhook_deliveries (status, next_attempt_at);

-- billing module
CREATE TABLE usage_records (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id        TEXT NOT NULL,
    call_session_id  TEXT NOT NULL UNIQUE,
    seconds          INTEGER NOT NULL,
    recorded_at      TEXT NOT NULL
);
CREATE INDEX usage_records_tenant ON usage_records (tenant_id, recorded_at);
