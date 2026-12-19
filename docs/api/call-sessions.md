# CallHub API: call sessions

Base URL when running locally: `http://127.0.0.1:8080`. All requests and responses are JSON.

## Authentication

Send your API key as a bearer token. The key decides the tenant; a request body can never choose one.

```text
Authorization: Bearer sk_test_demo_company_local_only
```

The two demo keys are local test keys created by `./lab setup`. They are not secrets.

## Errors

Every error has the same shape:

```json
{"error": {"type": "invalid_request_error", "code": "parameter_missing", "param": "destination",
           "message": "destination is required.", "request_id": "req_01a2..."}}
```

| type | HTTP | When |
|---|---|---|
| `invalid_request_error` | 400, 404, 405, 409, 413 | Something about the request is wrong |
| `authentication_error` | 401 | Missing or invalid API key |
| `idempotency_error` | 400, 409 | A problem with the Idempotency-Key (module 1) |
| `api_error` | 500 | Our fault |

Branch on `type` and `code`. They never change. `message` is for people and may change.

## Idempotency

Every POST accepts `Idempotency-Key: <1 to 255 printable characters>`.

| Situation | Response |
|---|---|
| First request with the key | Runs; the status and body are saved with the key |
| Retry: same key, same body, same API version | The saved response, plus `Idempotent-Replayed: true` |
| Same key, different body or version | `400 idempotency_error / idempotency_key_reused` |
| Same key while the first request is still running | `409 idempotency_error / idempotency_key_in_use`, `Retry-After: 1` |
| A failed request | Nothing is saved; a retry runs again |

Keys belong to one tenant. They are kept for 24 hours (`CALLHUB_IDEMPOTENCY_TTL_SECONDS`). After that, the same key starts a new operation.

## Versions

Send `CallHub-Version: <date>`. Without it, you get `2026-01-01`. An unknown version is `400 api_version_invalid`. (The second version, `2026-09-01`, is the module 1 challenge.)

## The call session object

```json
{
  "id": "cs_0193f2c4a1b2e8c1d4f9a0",
  "object": "call_session",
  "destination": "queue:sales",
  "routed_queue": "direct",
  "status": "queued",
  "provider_call_id": null,
  "metadata": {"crm_id": "42"},
  "created_at": "2026-01-05T10:00:00.123Z",
  "updated_at": "2026-01-05T10:00:00.123Z",
  "answered_at": null,
  "ended_at": null,
  "duration_seconds": null
}
```

`destination` is one of `queue:<name>`, an E.164 number such as `+15551234567`, or `sip:<user>@<host>`.

Statuses: `queued -> ringing -> in_progress -> completed`. `queued` and `ringing` may also become `canceled`; any of the first three may become `failed`.

## Endpoints

### POST /v1/call-sessions

Body: `destination` (required), `metadata` (optional object, at most 20 keys, string values). Any other field is rejected by name. Returns `201` with the call session.

### GET /v1/call-sessions/{id}

Returns `200`, or `404 resource_missing` (also for another tenant's call).

### GET /v1/call-sessions

Query: `limit` (1 to 100, default 10), `starting_after` (an id), `status`. Newest first.

```json
{"object": "list", "url": "/v1/call-sessions", "data": [ ... ], "has_more": true}
```

To get the next page, pass the last id you received as `starting_after`.

### POST /v1/call-sessions/{id}/transition

Body: `{"to": "in_progress"}`, or `{"to": "completed", "duration_seconds": 61}`. Returns `200`, or `409 invalid_transition`.

### GET /v1/events

The tenant's events, newest first, with the same pagination. Types: `call_session.created`, `.ringing`, `.in_progress`, `.completed`, `.failed`, `.canceled`.

### POST /v1/webhook-endpoint

Body: `{"url": "https://..."}`, or `{"url": null}` to stop. Returns the signing secret.

Deliveries are POSTs with the event as the body and these headers:

- `CallHub-Event-Id: evt_...`: de-duplicate on this; delivery is at least once
- `CallHub-Signature: t=<unix seconds>,v1=<hex HMAC-SHA256 of "<t>." + body>`

Verify the signature with the secret, and reject timestamps older than 5 minutes.

### GET /v1/usage?from=2026-01-01&to=2026-02-01

```json
{"object": "usage_summary", "from": "2026-01-01", "to": "2026-02-01", "calls": 12, "seconds": 734}
```

## Operational endpoints (no key needed)

- `GET /healthz`: status, active routing version, any routing load error, running workers
- `GET /metrics`: request counts and latency buckets per route, worker counters and gauges
- `GET /debug/threads`: a stack trace of every thread. Local labs only; never expose this publicly.
