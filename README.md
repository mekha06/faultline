# MiniCommerce v0.1 — NetSentinel testbed

Windows: extract the ZIP, open Docker Desktop in Linux container mode, open PowerShell in this folder.

```powershell
docker compose up -d --build
docker compose ps
```
Wait until all seven containers are healthy. Then run:
```powershell
Invoke-RestMethod http://localhost:3000/products
powershell -ExecutionPolicy Bypass -File .\smoke-test.ps1
```
Expected: two seeded products and a confirmed order. Each smoke test consumes one unit of stock. View logs with `docker compose logs -f order-service` (Ctrl+C exits log viewing). Stop with `docker compose down`. Reset all data with `docker compose down -v` (destructive, local test data only).

Five independent NestJS processes communicate over HTTP. PostgreSQL has four logical databases; Redis caches product lookups. Only the gateway is published to localhost. `/health` checks process liveness; `/ready` checks database connectivity where applicable. Redis is optional at runtime for product reads. Payment is simulated; no real money is involved.

## Limitations
Local lab only: shared database credentials, no authentication, no TLS, no telemetry yet. Uses pg directly rather than Prisma and npm rather than pnpm to reduce setup complexity. Dependencies have pinned direct versions but no generated lockfile. Order processing is not a durable distributed transaction: ambiguous failures are marked needs_review, and crashes can leave pending orders or reserved inventory. No automatic retries or reconciliation. Gateway readiness does not check downstream services. Docker build and runtime have not been tested in the authoring environment. Run the smoke test before adding instrumentation.

## NetSentinel backend API

The Stage 6 integration adds a FastAPI engine API and a localhost-only NestJS gateway. Start the Python engine from `ai-engine` with one worker so its monitor, process-local jobs, and remediation manager have one owner.

```powershell
Copy-Item .env.example .env
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Start the gateway from `backend` in another PowerShell window.

```powershell
Copy-Item .env.example .env
npm ci
npm run start:dev
```

The gateway is available at `http://127.0.0.1:4000/api`. It forwards to the engine at `http://127.0.0.1:8000/internal`. Remediation is off by default. `POST /api/monitor/start` accepts `{ "remediation_enabled": true }` to enable proposals for that running process. Proposals remain pending until an operator approves or rejects them through the API. Approval launches execution asynchronously and returns `202`.

Run API and existing remediation safety smoke tests from `ai-engine`.

```powershell
$env:PYTHONPATH = "."
.\.venv\Scripts\python.exe tests\api_smoke.py
.\.venv\Scripts\python.exe tests\approval_smoke.py
.\.venv\Scripts\python.exe tests\executor_smoke.py
.\.venv\Scripts\python.exe tests\monitor_remediation_smoke.py
```

The API keeps runtime jobs and deduplication in process memory. Report snapshots and remediation audit events are written under `ai-engine/reports`. An approved action interrupted by a process restart is marked for manual review and is never replayed. Operator identity is self-reported and is not authentication.

Set `NETSENTINEL_REPORTS_DIR` in `ai-engine/.env` to use another report root. The API, monitor, remediation manager, and audit writer share that root.

Synthetic API smoke records can be reviewed with a dry run from `ai-engine`.

```powershell
python tools\quarantine_synthetic_reports.py
```

After reviewing the exact file list and hashes, an operator can back up and move only the confirmed fixture records with an explicit confirmation phrase.

```powershell
python tools\quarantine_synthetic_reports.py --apply --confirm "QUARANTINE CONFIRMED SYNTHETIC REPORTS"
```

The quarantine is created beside `reports`. The remediation audit event log stays in the active report tree.
