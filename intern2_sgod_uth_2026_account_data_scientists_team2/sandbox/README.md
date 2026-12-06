# Sandbox smoke

Run from the project root:

```powershell
..\.venv\Scripts\python.exe sandbox\run_smoke.py
```

The runner loads `scenarios.json`, starts the local HTTP application on loopback, calls its
login, simulated MFA and export endpoints, and stores application logs and orchestration ground truth in separate
directories under `data/sandbox_runs/<run_id>/`. It updates `data/sources/sandbox.yaml` with
the generated application log's path and SHA-256, then sends that log through the regular
`ingest(..., purpose="events")` normalization pipeline. The sandbox mapping pseudonymizes
account, device, session, request and resource identifiers. The output dashboard reads only
standardized events.

Authentication values, session tokens and the one-time canary exist only in process memory.
The canary probe is sent in an HTTP header and rejected before parsing or event persistence.
Ground truth stays in `control_plane/ground_truth.json`; it is not an input to normalization or
the dashboard.
