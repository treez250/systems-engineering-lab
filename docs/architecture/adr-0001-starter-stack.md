# ADR-0001: Python standard library and SQLite for CallHub

Status: accepted (the workshop's starting point; module 10 asks you to defend or replace it)
Date: 2026-12-18

## Context

CallHub exists to be studied, measured and broken on a laptop. Anyone should be able to run it within a minute of cloning, on macOS, Linux or Windows, offline.

## Options

1. A web framework, an ORM and Postgres: closer to many production stacks; needs installs, a database server, and more to learn before the first lesson.
2. Python's standard library and SQLite: nothing to install; one file holds all data; every line of the HTTP layer is readable.
3. Another language: faster, but less readable for most learners.

## Decision

Option 2. Python 3.11 or newer, standard library only, SQLite in WAL mode. Module 4 uses Postgres through `psql`, with no Python driver.

## Why

- Zero setup keeps the first hour about the ideas, not the tooling.
- Nothing is hidden: idempotency, pagination, retries and backups are all written out.
- SQLite's single writer makes concurrency problems easy to reason about, and its limits are themselves a lesson.

## Consequences

- One writer at a time. Throughput numbers are lower than a production database would give.
- The HTTP server is a teaching server. Do not expose it to the internet.
- Every dependency added later needs a written reason (module 10 checks this).

## Revisit when

You want several CallHub processes writing at once, or a module needs a feature SQLite lacks.
