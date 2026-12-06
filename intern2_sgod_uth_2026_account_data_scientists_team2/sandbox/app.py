"""Small local-only application that emits structured events through real HTTP endpoints."""

from __future__ import annotations

import csv
import hmac
import json
import os
import secrets
import threading
import uuid
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


EVENT_COLUMNS = [
    "event_key",
    "event_time",
    "observed_at",
    "available_at",
    "account_id",
    "device_id",
    "session_id",
    "request_id",
    "resource_id",
    "trace_id",
    "event_class",
    "action_type",
    "stage",
    "outcome",
    "resource_type",
    "requested_records",
    "completed_records",
    "route_template",
]


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


class SandboxApplication:
    """Application-owned authentication and export authorization, independent of research."""

    credentials = {
        "sandbox_case_user": "requester",
        "sandbox_control_user": "report_reader",
    }
    export_limits = {"requester": 100, "report_reader": 1000}

    def __init__(self, output: Path, *, password: str, otp: str, canary: str):
        self.output = output
        self.output.mkdir(parents=True, exist_ok=True)
        self.events_path = output / "application_events.csv"
        self.trace_path = output / "application_trace.jsonl"
        self.password = password
        self.otp = otp
        self.canary = canary
        self.sessions: dict[str, dict[str, Any]] = {}
        self.canary_rejections = 0
        self.lock = threading.Lock()

    def _emit(
        self,
        *,
        trace_id: str,
        route: str,
        account: str,
        device: str,
        session: str,
        action: str,
        event_class: str,
        stage: str,
        outcome: str,
        request: str = "",
        resource: str = "",
        resource_type: str = "",
        requested: int | None = None,
        completed: int | None = None,
        observed_at: str,
    ) -> str:
        # The HTTP receive timestamp is the source event time; each log write follows it.
        event_time = utc_now()
        observed_time = max(observed_at, utc_now())
        event_key = secrets.token_hex(16)
        row = {
            "event_key": event_key,
            "event_time": event_time,
            "observed_at": observed_time,
            "available_at": utc_now(),
            "account_id": account,
            "device_id": device,
            "session_id": session,
            "request_id": request,
            "resource_id": resource,
            "trace_id": trace_id,
            "event_class": event_class,
            "action_type": action,
            "stage": stage,
            "outcome": outcome,
            "resource_type": resource_type,
            "requested_records": requested,
            "completed_records": completed,
            "route_template": route,
        }
        with self.lock:
            new_file = not self.events_path.exists()
            with self.events_path.open("a", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=EVENT_COLUMNS)
                if new_file:
                    writer.writeheader()
                writer.writerow(row)
                stream.flush()
                os.fsync(stream.fileno())
        return event_key

    def audit(self, record: dict[str, Any]) -> None:
        # Request bodies, credentials, MFA codes, session tokens and headers are never logged.
        with self.lock, self.trace_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def process(self, route: str, payload: dict[str, Any], trace_id: str, received_at: str):
        event_keys: list[str] = []
        decision = "accepted"
        if route == "/login":
            account = payload.get("username")
            device = payload.get("device_id")
            password_ok = isinstance(payload.get("password"), str) and hmac.compare_digest(
                payload["password"], self.password
            )
            if account not in self.credentials or not device or not password_ok:
                return 401, {"error": "authentication_failed"}, "authentication_failed", event_keys
            session = secrets.token_urlsafe(24)
            self.sessions[session] = {
                "account": account,
                "device": device,
                "role": self.credentials[account],
                "mfa": False,
            }
            event_keys.append(
                self._emit(
                    trace_id=trace_id,
                    route=route,
                    account=account,
                    device=device,
                    session=session,
                    action="login",
                    event_class="authentication",
                    stage="attempted",
                    outcome="success",
                    observed_at=received_at,
                )
            )
            return 200, {"session_token": session}, decision, event_keys

        if route == "/mfa/verify":
            session = payload.get("session_token")
            context = self.sessions.get(session)
            code = payload.get("code")
            if context is None or not isinstance(code, str) or not hmac.compare_digest(code, self.otp):
                return 401, {"error": "mfa_failed"}, "mfa_failed", event_keys
            context["mfa"] = True
            event_keys.append(
                self._emit(
                    trace_id=trace_id,
                    route=route,
                    account=context["account"],
                    device=context["device"],
                    session=session,
                    action="mfa_verify",
                    event_class="authentication",
                    stage="attempted",
                    outcome="success",
                    observed_at=received_at,
                )
            )
            event_keys.append(
                self._emit(
                    trace_id=trace_id,
                    route=route,
                    account=context["account"],
                    device=context["device"],
                    session=session,
                    action="session_create",
                    event_class="session_activity",
                    stage="completed",
                    outcome="success",
                    observed_at=received_at,
                )
            )
            return 200, {"mfa": "passed"}, decision, event_keys

        if route == "/exports":
            session = payload.get("session_token")
            context = self.sessions.get(session)
            records = payload.get("records")
            if (
                context is None
                or not context["mfa"]
                or isinstance(records, bool)
                or not isinstance(records, int)
                or records <= 0
            ):
                return 401, {"error": "session_or_request_invalid"}, "request_invalid", event_keys
            request_id = secrets.token_hex(16)
            resource_id = "synthetic_monthly_report"
            base = {
                "trace_id": trace_id,
                "route": route,
                "account": context["account"],
                "device": context["device"],
                "session": session,
                "request": request_id,
                "resource": resource_id,
                "resource_type": "report",
                "requested": records,
                "observed_at": received_at,
            }
            event_keys.append(
                self._emit(
                    **base,
                    action="data_export",
                    event_class="resource_activity",
                    stage="requested",
                    outcome="pending",
                )
            )
            limit = self.export_limits[context["role"]]
            if records > limit:
                event_keys.append(
                    self._emit(
                        **base,
                        action="data_export",
                        event_class="resource_activity",
                        stage="decided",
                        outcome="denied",
                    )
                )
                return (
                    403,
                    {"request_id": request_id, "status": "denied"},
                    "business_policy_denied",
                    event_keys,
                )
            event_keys.append(
                self._emit(
                    **base,
                    action="data_export",
                    event_class="resource_activity",
                    stage="decided",
                    outcome="success",
                )
            )
            event_keys.append(
                self._emit(
                    **base,
                    action="data_export",
                    event_class="resource_activity",
                    stage="completed",
                    outcome="success",
                    completed=records,
                )
            )
            return (
                200,
                {"request_id": request_id, "status": "completed", "records": records},
                "business_policy_allowed",
                event_keys,
            )

        return 404, {"error": "not_found"}, "route_not_found", event_keys


class Handler(BaseHTTPRequestHandler):
    server_version = "SandboxApp/1.0"

    @property
    def app(self) -> SandboxApplication:
        return self.server.app  # type: ignore[attr-defined]

    def _respond(self, status: int, payload: dict[str, Any], trace_id: str) -> None:
        data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Trace-Id", trace_id)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler interface
        trace_id = uuid.uuid4().hex
        route = urlsplit(self.path).path
        if route != "/health":
            status, payload, decision = 404, {"error": "not_found"}, "route_not_found"
        else:
            status, payload, decision = 200, {"status": "ready"}, "health_check"
        self._respond(status, payload, trace_id)
        self.app.audit(
            {"trace_id": trace_id, "route": route, "status": status, "decision": decision}
        )

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler interface
        trace_id = uuid.uuid4().hex
        received_at = utc_now()
        route = urlsplit(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        if length > 8192:
            self._respond(413, {"error": "request_too_large"}, trace_id)
            self.app.audit(
                {"trace_id": trace_id, "route": route, "status": 413, "decision": "too_large"}
            )
            return
        raw = self.rfile.read(length)
        raw_headers = self.headers.as_string()
        if self.app.canary and (
            self.app.canary in raw.decode("utf-8", errors="ignore")
            or self.app.canary in raw_headers
        ):
            # This guard runs before JSON parsing, event emission, or persistence of request data.
            self.app.canary_rejections += 1
            status, response, decision, event_keys = (
                422,
                {"error": "sensitive_input_rejected", "logged_value": False},
                "ingress_canary_blocked",
                [],
            )
        elif route not in {"/login", "/mfa/verify", "/exports"}:
            status, response, decision, event_keys = (
                404,
                {"error": "not_found"},
                "route_not_found",
                [],
            )
        else:
            try:
                payload = json.loads(raw.decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ValueError
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
                status, response, decision, event_keys = (
                    400,
                    {"error": "invalid_request"},
                    "invalid_request",
                    [],
                )
            else:
                status, response, decision, event_keys = self.app.process(
                    route, payload, trace_id, received_at
                )
        self._respond(status, response, trace_id)
        self.app.audit(
            {
                "trace_id": trace_id,
                "route": route,
                "status": status,
                "decision": decision,
                "event_keys": event_keys,
                "canary_probe": "rejected" if decision == "ingress_canary_blocked" else None,
                "sensitive_values_logged": False,
            }
        )

    def log_message(self, format: str, *args: Any) -> None:
        # Do not echo the raw URL or other client-controlled text into stderr logs.
        return


def make_server(host: str, port: int, app: SandboxApplication) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    server.app = app  # type: ignore[attr-defined]
    return server
