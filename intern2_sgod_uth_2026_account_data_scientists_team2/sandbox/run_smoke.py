"""Run the HTTP application scenarios and normalize its emitted log through ABSG."""

from __future__ import annotations

import csv
import hashlib
import html
import json
import os
import secrets
import sys
import tempfile
import threading
import urllib.error
import urllib.request
import uuid
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from absg_data.jobs.ingest import ingest  # noqa: E402
from absg_data.storage.layout import Layout  # noqa: E402

from app import SandboxApplication, make_server  # noqa: E402


def stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def call(base: str, route: str, payload: dict, *, canary: str = "") -> tuple[int, dict]:
    headers = {"Content-Type": "application/json"}
    if canary:
        headers["X-Research-Canary"] = canary
    request = urllib.request.Request(
        base + route,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        response = urllib.request.urlopen(request, timeout=10)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.status, json.loads(response.read().decode("utf-8"))


def scan_for_canary(root: Path, canary: str) -> list[str]:
    leaks = []
    candidates = [root] if root.is_file() else root.rglob("*")
    for path in candidates:
        if path.is_file():
            try:
                if canary.encode() in path.read_bytes():
                    leaks.append(path.as_posix())
            except OSError:
                leaks.append(path.as_posix() + " (unreadable)")
    return leaks


def main() -> None:
    run_id = "sandbox-" + stamp() + "-" + uuid.uuid4().hex[:8]
    run_dir = ROOT / "data/sandbox_runs" / run_id
    app_dir = run_dir / "application"
    truth_dir = run_dir / "control_plane"
    truth_dir.mkdir(parents=True, exist_ok=True)
    password, otp = secrets.token_urlsafe(24), f"{secrets.randbelow(1_000_000):06d}"
    canary = "CANARY_SECRET_" + secrets.token_hex(24)
    app = SandboxApplication(app_dir, password=password, otp=otp, canary=canary)
    server = make_server("127.0.0.1", 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    scenarios = []
    responses = []
    try:
        with urllib.request.urlopen(base + "/health", timeout=10) as health:
            assert health.status == 200

        # Canary probe is rejected at HTTP ingress before JSON parsing or event writes.
        status, body = call(base, "/login", {"username": "sandbox_case_user"}, canary=canary)
        assert status == 422 and body.get("logged_value") is False
        responses.append(json.dumps(body))

        fixture = json.loads((ROOT / "sandbox/scenarios.json").read_text(encoding="utf-8"))
        for scenario_spec in fixture["scenarios"]:
            scenario = scenario_spec["scenario"]
            username = scenario_spec["username"]
            device = scenario_spec["device_id"]
            records = scenario_spec["requested_records"]
            expected = scenario_spec["expected_export_status"]
            status, login = call(
                base,
                "/login",
                {"username": username, "password": password, "device_id": device},
            )
            assert status == 200
            token = login["session_token"]
            status, mfa = call(base, "/mfa/verify", {"session_token": token, "code": otp})
            assert status == 200 and mfa["mfa"] == "passed"
            status, export = call(
                base, "/exports", {"session_token": token, "records": records}
            )
            assert (status, export["status"]) == (
                (403, "denied") if expected == "denied" else (200, "completed")
            )
            responses.append(json.dumps(export))
            scenarios.append(
                {
                    "scenario": scenario,
                    "account_id": username,
                    "request_id": export["request_id"],
                    "trace_id": "captured_from_application_log",
                    "requested_records": records,
                    "expected_export_status": expected,
                    "http_status": status,
                }
            )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    # Resolve raw trace IDs by request ID outside the normalized event pipeline.
    with app.events_path.open(encoding="utf-8", newline="") as stream:
        raw_rows = list(csv.DictReader(stream))
    for scenario in scenarios:
        linked = [r for r in raw_rows if r["request_id"] == scenario["request_id"]]
        assert linked
        scenario["trace_id"] = linked[0]["trace_id"]
        scenario["event_keys"] = [r["event_key"] for r in linked]
        scenario["observed_stages"] = [r["stage"] for r in linked]
    truth_path = truth_dir / "ground_truth.json"
    truth_path.write_text(
        json.dumps(
            {
                "run_id": run_id,
                "kind": "application_control_flow_ground_truth",
                "warning": "Synthetic app policy outcome; not a real maliciousness label.",
                "canary_probe": {"sent": True, "http_status": 422, "logged_value": False},
                "scenarios": scenarios,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    layout = Layout.resolve(ROOT)
    event_path = app.events_path.resolve()
    if not event_path.is_relative_to(layout.inputs):
        raise ValueError("sandbox_event_log_must_be_inside_input_root")
    source_manifest = {
        "source_id": "sandbox",
        "name": "Local account export sandbox application",
        "release": "1.0.0",
        "provenance": {
            "data_origin": "sandbox_observed",
            "description": "Synthetic events emitted by local HTTP application endpoints.",
        },
        "resources": [
            {
                "resource": "app_events",
                "path": event_path.relative_to(layout.inputs).as_posix(),
                "role": "source_log",
                "format": "csv",
                "size_bytes": event_path.stat().st_size,
                "sha256": digest(event_path),
            }
        ],
    }
    manifest_path = ROOT / "data/sources/sandbox.yaml"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(yaml.safe_dump(source_manifest, sort_keys=False), encoding="utf-8")

    key_version = "K" + datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    os.environ["PSEUDONYM_KEY_VERSION"] = key_version
    os.environ[f"PSEUDONYM_HMAC_KEY_{key_version}"] = secrets.token_hex(32)
    mapping_path = ROOT / "mappings/sandbox/app_events.yaml"
    temp_root = ROOT / "data/tmp/absg-http-k2-accessible"
    original_mkdtemp = tempfile.mkdtemp

    def workspace_mkdtemp(prefix: str, dir: str | os.PathLike[str]) -> str:
        # Windows tempfile.mkdtemp creates ACL-restricted directories in this sandbox;
        # mkdir inherits the workspace ACL and remains private to this local run.
        path = Path(dir) / f"{prefix}{secrets.token_hex(4)}"
        path.mkdir(parents=True)
        return str(path)

    tempfile.mkdtemp = workspace_mkdtemp
    try:
        normalized = ingest(
            ROOT,
            mapping_path,
            cache=None,
            temp_dir=temp_root,
            run_id=run_id + "-normalize",
            batch_rows=5,
            purpose="events",
        )
    finally:
        tempfile.mkdtemp = original_mkdtemp
    if normalized["counts"]["accepted_records"] != len(raw_rows):
        raise AssertionError("normalized_record_count_mismatch")
    if normalized["counts"]["rejected_records"] != 0:
        raise AssertionError("normalized_records_rejected")

    standard_artifacts = [a for a in normalized["artifacts"] if a["role"] == "standardized"]
    parquet_paths = [layout.outputs / a["path"] for a in standard_artifacts]
    connection = duckdb.connect()
    result_cursor = connection.execute(
        "SELECT raw_ref, event_time, observed_at, available_at, account_key, request_id, action_type, "
        "stage, outcome, requested_record_count, completed_record_count, route_template "
        "FROM read_parquet(?) ORDER BY event_time, raw_ref",
        [[str(path) for path in parquet_paths]],
    )
    row_columns = [column[0] for column in result_cursor.description]
    rows = [dict(zip(row_columns, values, strict=True)) for values in result_cursor.fetchall()]
    if not all(r["event_time"] <= r["observed_at"] <= r["available_at"] for r in rows):
        raise AssertionError("timestamp_order_invalid")
    if sum(r["action_type"] == "data_export" for r in rows) != 5:
        raise AssertionError("export_lifecycle_incomplete")

    # Verify point-in-time behavior and each request's lifecycle against isolated ground truth.
    verified = []
    for scenario in scenarios:
        raw = [r for r in raw_rows if r["request_id"] == scenario["request_id"]]
        export_rows = [r for r in raw if r["action_type"] == "data_export"]
        expected_stages = ["requested", "decided"] if scenario["expected_export_status"] == "denied" else ["requested", "decided", "completed"]
        assert [r["stage"] for r in export_rows] == expected_stages
        req = next(r for r in export_rows if r["stage"] == "requested")
        assert req["outcome"] == "pending" and not req["completed_records"]
        assert all(r["event_time"] >= req["event_time"] for r in export_rows[1:])
        source_ordinals = {
            f"app_events:{index}"
            for index, source_row in enumerate(raw_rows, start=1)
            if source_row["request_id"] == scenario["request_id"]
            and source_row["action_type"] == "data_export"
        }
        standardized_lifecycle = [r for r in rows if r["raw_ref"] in source_ordinals]
        standardized_lifecycle.sort(key=lambda r: int(r["raw_ref"].rsplit(":", 1)[1]))
        assert [r["stage"] for r in standardized_lifecycle] == expected_stages
        assert all(
            earlier["available_at"] <= later["event_time"]
            for earlier, later in zip(standardized_lifecycle, standardized_lifecycle[1:])
        )
        normalized_request = next(r for r in standardized_lifecycle if r["stage"] == "requested")
        assert normalized_request["outcome"] == "pending"
        assert normalized_request["completed_record_count"] is None
        normalized_request_ids = {r["request_id"] for r in standardized_lifecycle}
        assert len(normalized_request_ids) == 1
        assert normalized_request_ids != {scenario["request_id"]}
        verified.append(
            {
                "scenario": scenario["scenario"],
                "lifecycle": expected_stages,
                "request_time_outcome": "pending",
                "request_time_has_completion": False,
                "standardized_lifecycle_verified": True,
                "prior_stage_available_before_next_stage": True,
                "request_identifier_pseudonymized": True,
                "ground_truth_linked": True,
            }
        )

    dashboard_run = run_id + "-dashboard"
    dashboard_dir = layout.outputs / "runs" / dashboard_run
    dashboard_dir.mkdir(parents=True, exist_ok=True)
    dashboard_fields = [
        "event_time", "account_key", "request_id", "action_type", "stage", "outcome",
        "requested_record_count", "completed_record_count",
    ]
    table_rows = "\n".join(
        "<tr>" + "".join(f"<td>{html.escape(str(row[field]))}</td>" for field in dashboard_fields) + "</tr>"
        for row in rows
    )
    dashboard_path = dashboard_dir / "dashboard.html"
    dashboard_path.write_text(
        "<!doctype html><meta charset='utf-8'><title>Sandbox smoke</title>"
        "<h1>Sandbox event dashboard</h1><p>Standardized pipeline output; pseudonymous identifiers.</p>"
        f"<p>Events: {len(rows)} | Accepted: {normalized['counts']['accepted_records']} | "
        f"Rejected: {normalized['counts']['rejected_records']}</p>"
        "<table border='1'><thead><tr><th>event_time</th><th>account_key</th><th>request_id</th>"
        "<th>action</th><th>stage</th><th>outcome</th><th>requested</th><th>completed</th></tr></thead>"
        f"<tbody>{table_rows}</tbody></table>",
        encoding="utf-8",
    )
    lineage = {
        "run_id": dashboard_run,
        "source_manifest_sha256": digest(manifest_path),
        "source_log_sha256": digest(event_path),
        "mapping_sha256": digest(mapping_path),
        "scenario_fixture_sha256": digest(ROOT / "sandbox/scenarios.json"),
        "normalization_run_id": normalized["run_id"],
        "normalization_manifest_sha256": digest(layout.outputs / "runs" / normalized["run_id"] / "manifest.json"),
        "standardized_artifacts": standard_artifacts,
        "dashboard_sha256": digest(dashboard_path),
        "ground_truth_path": truth_path.relative_to(ROOT).as_posix(),
        "ground_truth_sha256": digest(truth_path),
    }
    (dashboard_dir / "lineage.json").write_text(json.dumps(lineage, indent=2) + "\n", encoding="utf-8")
    artifacts_to_scan = [run_dir, dashboard_dir, layout.outputs / "runs" / normalized["run_id"]]
    canary_leaks = [leak for directory in artifacts_to_scan for leak in scan_for_canary(directory, canary)]
    canary_leaks.extend(scan_for_canary(manifest_path, canary))
    if canary_leaks:
        raise AssertionError("secret_canary_leak_detected")
    assert app.canary_rejections == 1

    report = [
        "# Sandbox smoke test — E",
        "",
        f"- Status: **PASS** ({run_id})",
        "- App: local loopback HTTP endpoints `/login`, `/mfa/verify`, `/exports`; the endpoints generated the application event log.",
        "- Scenario fixture: `sandbox/scenarios.json` (action definitions only; no prebuilt app logs).",
        "- Business authorization: independent app role limits; the research gateway was not called.",
        f"- Scenarios: one denied export candidate (500 requested; max 100) and one completed control export (20 requested). Both used real endpoint calls.",
        f"- Pipeline: `{normalized['run_id']}`; accepted {normalized['counts']['accepted_records']}, rejected {normalized['counts']['rejected_records']}, batches {normalized['gates']['batches']}.",
        f"- Time provenance: native ISO-8601 timestamps; event_time ≤ observed_at ≤ available_at for all {len(rows)} normalized events.",
        f"- Point-in-time/lifecycle: {json.dumps(verified, ensure_ascii=False)}",
        "- Lineage: dashboard lineage records hashes for source, source manifest, mapping, normalization manifest, standardized artifacts, dashboard, and separate control-plane ground truth.",
        f"- Secret canary: ingress rejected (HTTP 422); exact-token scan across application, ground truth, source manifest, normalized run, dashboard and report found no leak.",
        "- Dashboard: `data/runs/" + dashboard_run + "/dashboard.html` (reads standardized events; identifiers are pseudonymous).",
        "- Ground truth: `data/sandbox_runs/" + run_id + "/control_plane/ground_truth.json` (kept outside the source log and normalization input).",
        "- Limitation: this confirms synthetic application flow and pipeline compatibility only; it is not evidence of real maliciousness or detector performance.",
        "",
    ]
    report_path = ROOT / "reports/sandbox_smoke.md"
    report_path.write_text("\n".join(report), encoding="utf-8")
    if scan_for_canary(report_path, canary):
        raise AssertionError("secret_canary_leak_detected")
    # Remove the ephemeral pseudonymization key from the child process environment.
    os.environ.pop(f"PSEUDONYM_HMAC_KEY_{key_version}", None)
    os.environ.pop("PSEUDONYM_KEY_VERSION", None)
    print(json.dumps({"status": "PASS", "run_id": run_id, "normalized_run_id": normalized["run_id"], "dashboard": dashboard_path.as_posix(), "report": "reports/sandbox_smoke.md"}, indent=2))


if __name__ == "__main__":
    main()
