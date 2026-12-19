-- analytics module (module 02 challenge): calls per queue per hour, built from events.
CREATE TABLE analytics_queue_hourly (
    tenant_id  TEXT NOT NULL,
    queue      TEXT NOT NULL,
    hour       TEXT NOT NULL,          -- "2026-01-05T10"
    calls      INTEGER NOT NULL,
    PRIMARY KEY (tenant_id, queue, hour)
);
