# Sandbox smoke test — E

- Status: **PASS** (sandbox-20261205T194106Z-9066e099)
- App: local loopback HTTP endpoints `/login`, `/mfa/verify`, `/exports`; the endpoints generated the application event log.
- Business authorization: independent app role limits; the research gateway was not called.
- Scenarios: one denied export candidate (500 requested; max 100) and one completed control export (20 requested). Both used real endpoint calls.
- Pipeline: `sandbox-20261205T194106Z-9066e099-normalize`; accepted 11, rejected 0, batches 3.
- Time provenance: native ISO-8601 timestamps; event_time ≤ observed_at ≤ available_at for all 11 normalized events.
- Point-in-time/lifecycle: [{"scenario": "suspicious_candidate", "lifecycle": ["requested", "decided"], "request_time_outcome": "pending", "request_time_has_completion": false, "standardized_lifecycle_verified": true, "prior_stage_available_before_next_stage": true, "request_identifier_pseudonymized": true, "ground_truth_linked": true}, {"scenario": "valid_control", "lifecycle": ["requested", "decided", "completed"], "request_time_outcome": "pending", "request_time_has_completion": false, "standardized_lifecycle_verified": true, "prior_stage_available_before_next_stage": true, "request_identifier_pseudonymized": true, "ground_truth_linked": true}]
- Lineage: dashboard lineage records hashes for source, source manifest, mapping, normalization manifest, standardized artifacts, dashboard, and separate control-plane ground truth.
- Secret canary: ingress rejected (HTTP 422); exact-token scan across application, ground truth, source manifest, normalized run, dashboard and report found no leak.
- Dashboard: `data/runs/sandbox-20261205T194106Z-9066e099-dashboard/dashboard.html` (reads standardized events; identifiers are pseudonymous).
- Ground truth: `data/sandbox_runs/sandbox-20261205T194106Z-9066e099/control_plane/ground_truth.json` (kept outside the source log and normalization input).
- Limitation: this confirms synthetic application flow and pipeline compatibility only; it is not evidence of real maliciousness or detector performance.
