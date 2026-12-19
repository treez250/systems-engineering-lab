"""A small HTTP layer on the standard library: requests, responses, errors, routing."""

from __future__ import annotations

import json
import re
import secrets
import sys
import threading
import time
import traceback
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit

from . import ids

MAX_BODY_BYTES = 64 * 1024


class ApiError(Exception):
    """An error with a stable, documented shape. Clients branch on `type` and `code`."""

    def __init__(
        self,
        status: int,
        type_: str,
        code: str,
        message: str,
        param: str | None = None,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(message)
        self.status = status
        self.type = type_
        self.code = code
        self.message = message
        self.param = param
        self.headers = headers or {}

    def to_body(self, request_id: str) -> dict[str, Any]:
        error = {"type": self.type, "code": self.code, "message": self.message, "request_id": request_id}
        if self.param:
            error["param"] = self.param
        return {"error": error}


def invalid(code: str, message: str, param: str | None = None, status: int = 400) -> ApiError:
    return ApiError(status, "invalid_request_error", code, message, param)


def not_found(message: str) -> ApiError:
    return ApiError(404, "invalid_request_error", "resource_missing", message)


@dataclass
class Response:
    status: int
    body: Any = None
    headers: dict[str, str] = field(default_factory=dict)

    def encode(self) -> bytes:
        if self.body is None:
            return b""
        if isinstance(self.body, (bytes, bytearray)):
            return bytes(self.body)
        if isinstance(self.body, str):
            return self.body.encode()
        return json.dumps(self.body, separators=(",", ":"), sort_keys=True).encode()


@dataclass
class Request:
    method: str
    path: str
    query: dict[str, str]
    headers: dict[str, str]
    body: bytes
    request_id: str = field(default_factory=ids.new_request_id)
    params: dict[str, str] = field(default_factory=dict)
    route: str = "unmatched"
    tenant: Any = None

    def header(self, name: str) -> str | None:
        return self.headers.get(name.lower())

    def json(self) -> dict[str, Any]:
        if not self.body:
            return {}
        try:
            value = json.loads(self.body)
        except (ValueError, UnicodeDecodeError):
            raise invalid("invalid_json", "The request body is not valid JSON.")
        if not isinstance(value, dict):
            raise invalid("invalid_json", "The request body must be a JSON object.")
        return value


Handler = Callable[[Request], Response]


class Router:
    def __init__(self) -> None:
        self._routes: list[tuple[str, re.Pattern[str], str, Handler]] = []

    def add(self, method: str, pattern: str, handler: Handler) -> None:
        """pattern uses {name} placeholders, for example /v1/call-sessions/{id}."""
        regex = "^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", pattern) + "$"
        self._routes.append((method, re.compile(regex), f"{method} {pattern}", handler))

    def match(self, request: Request) -> Handler:
        path_matched = False
        for method, regex, name, handler in self._routes:
            found = regex.match(request.path)
            if not found:
                continue
            path_matched = True
            if method == request.method:
                request.params = found.groupdict()
                request.route = name
                return handler
        if path_matched:
            raise ApiError(405, "invalid_request_error", "method_not_allowed", f"{request.method} is not allowed on {request.path}.")
        raise not_found(f"No such route: {request.method} {request.path}")


def _make_handler_class(app: Any) -> type[BaseHTTPRequestHandler]:
    class CallHubHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "CallHub/0.1"

        def log_message(self, format: str, *args: Any) -> None:  # silence default stderr log
            return

        def _handle(self) -> None:
            started = time.perf_counter()
            parts = urlsplit(self.path)
            query = {k: v[0] for k, v in parse_qs(parts.query, keep_blank_values=True).items()}
            headers = {k.lower(): v for k, v in self.headers.items()}
            raw_length = (headers.get("content-length") or "0").strip()
            if not raw_length.isdigit():  # rejects "-1", "abc", "1e9": never read an unbounded amount
                request = Request(self.command, parts.path, query, headers, b"")
                error = ApiError(400, "invalid_request_error", "content_length_invalid", "Content-Length must be a whole number.")
                response = Response(400, error.to_body(request.request_id))
                self.close_connection = True
            elif int(raw_length) > MAX_BODY_BYTES:
                request = Request(self.command, parts.path, query, headers, b"")
                error = ApiError(413, "invalid_request_error", "body_too_large", "Request body is too large.")
                response = Response(413, error.to_body(request.request_id))
                self.close_connection = True  # the unread body would corrupt the next request on this connection
            else:
                length = int(raw_length)
                body = self.rfile.read(length) if length > 0 else b""
                request = Request(self.command, parts.path, query, headers, body)
                response = app.dispatch(request)
            payload = response.encode()
            self.send_response(response.status)
            content_type = "application/json" if not isinstance(response.body, (str, bytes)) else "text/plain; charset=utf-8"
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Request-Id", request.request_id)
            for name, value in response.headers.items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(payload)
            app.observe(request, response, (time.perf_counter() - started) * 1000)

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

    return CallHubHandler


class CallHubServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 128


def make_server(app: Any, host: str, port: int) -> CallHubServer:
    return CallHubServer((host, port), _make_handler_class(app))


def serve_in_thread(app: Any, host: str = "127.0.0.1", port: int = 0) -> tuple[CallHubServer, threading.Thread]:
    """Start a server on a background thread. Tests and labs use this."""
    server = make_server(app, host, port)
    thread = threading.Thread(target=server.serve_forever, name="http", daemon=True)
    thread.start()
    return server, thread


def internal_error(request: Request, exc: BaseException) -> Response:
    if type(exc).__name__ == "InjectedFault":  # a lab switched this on; one line is enough
        print(f"{request.request_id} {exc}", file=sys.stderr)
    else:
        traceback.print_exception(type(exc), exc, exc.__traceback__, file=sys.stderr)
    error = ApiError(500, "api_error", "internal_error", "Something went wrong on our side.")
    return Response(500, error.to_body(request.request_id))


def new_secret(prefix: str) -> str:
    return f"{prefix}_{secrets.token_urlsafe(24)}"
