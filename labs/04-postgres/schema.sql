-- Module 04 schema: a call log shaped like CallHub's, with numeric ids for compact indexes.
-- Only primary keys exist at the start. Finding the right indexes is the exercise.
DROP TABLE IF EXISTS call_sessions;
DROP TABLE IF EXISTS tenants;

CREATE TABLE tenants (
    id    integer PRIMARY KEY,
    name  text NOT NULL
);

CREATE TABLE call_sessions (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id         integer NOT NULL REFERENCES tenants(id),
    destination       text NOT NULL,
    routed_queue      text NOT NULL,
    status            text NOT NULL,
    created_at        timestamptz NOT NULL,
    duration_seconds  integer
);
