# NetSentinel

**AI-Powered Autonomous Site Reliability Engineering with Human-Controlled Remediation.**

NetSentinel is a hackathon MVP for observing a distributed application, detecting operational anomalies, and investigating incidents with an AI agent that can use infrastructure and observability tools. It turns collected evidence into an investigation report and can propose a deterministic recovery action. A human must approve remediation before the restricted executor runs it; NetSentinel then verifies service recovery and continues monitoring for incident resolution.

**Hackathon development period:** 26 December 2026, 2:00 PM IST to 27 December 2026, 8:00 PM IST.

## Live demo

- **Public dashboard:** [https://cos-kills-double-crops.trycloudflare.com](https://cos-kills-double-crops.trycloudflare.com)
- **Demonstration video:** *To be added before submission (maximum three minutes).*

The public dashboard runs in read-only mode. It displays sanitized live status and history. It cannot change monitoring, submit an investigation, or approve or reject remediation. Full interactive remediation is demonstrated in the video and is available in the local dashboard. Cloudflare Quick Tunnel URLs are temporary; the workstation and tunnel process must stay online.

## Problem

Distributed service failures rarely appear as one clear signal. A service can be alive while its dependencies fail, a successful HTTP response can conceal a failed business transaction, and a high resource metric can occur without user impact. Operators need to correlate container state, metrics, logs, traces, service readiness, and business outcomes. Manual diagnosis and recovery can add delay, while unrestricted automation can create unsafe changes.

## Solution and objectives

NetSentinel combines continuous monitoring and rule-based anomaly detection with an AI investigation workflow that gathers evidence from approved tools. The investigation can explain what the evidence supports and where uncertainty remains. A separate deterministic policy selects eligible recovery actions. Operators review proposals and approve or reject them through the dashboard. Approved commands are revalidated, executed from a fixed allowlist, and followed by recovery checks.

The project aims to:

- Detect service, latency, error, and resource anomalies in a small distributed testbed.
- Correlate metrics, logs, traces, Docker state, and incident history during investigation.
- Keep AI reasoning separate from infrastructure command execution.
- Require an explicit human decision before controlled remediation.
- Distinguish service recovery checks from a successful business transaction.
- Retain investigation, incident, remediation, and audit history for review.

## Key features

- Live overview of container counts, service health, active incidents, approvals, and telemetry.
- Container inventory with health, restart, OOM, and missing-service state.
- Incident lifecycle and links to investigation evidence and remediation records.
- Asynchronous LangGraph investigations with evidence and persisted report history.
- Human-approved remediation with fixed policy-generated Docker commands.
- Recovery verification and monitor-driven incident resolution.
- Grafana dashboards backed by Prometheus, Loki, and Tempo.
- A localhost-only public server that serves the production frontend and exposes sanitized, allowlisted GET APIs through Cloudflare Tunnel.

## System architecture

```mermaid
flowchart LR
  Browser[Operator browser]
  DevUI[React + TypeScript + Vite at localhost:5173]
  PublicEdge[Cloudflare Tunnel]
  PublicServer[Read-only Node server at 127.0.0.1:8088]
  Gateway[NestJS API gateway at 127.0.0.1:4000]
  Engine[FastAPI AI engine at 127.0.0.1:8000]
  Mini[MiniCommerce services\nAPI Gateway, User, Product, Order, Payment]
  Data[(PostgreSQL and Redis)]
  Collector[OpenTelemetry Collector]
  Prom[Prometheus]
  CAdvisor[cAdvisor]
  Alloy[Grafana Alloy]
  Loki[Grafana Loki]
  Tempo[Grafana Tempo]
  Grafana[Grafana]

  Browser --> DevUI
  DevUI -->|local API| Gateway
  Browser --> PublicEdge --> PublicServer
  PublicServer -->|sanitized allowlisted GET only| Gateway
  Gateway --> Engine
  Engine -->|inspect and monitor| Mini
  Mini --> Data
  Mini -->|OTLP metrics and traces| Collector
  Collector -->|Prometheus scrape endpoint| Prom
  Collector --> Tempo
  CAdvisor -->|container metrics| Prom
  Alloy -->|container logs| Loki
  Engine -->|query metrics, logs, traces| Prom
  Engine --> Loki
  Engine --> Tempo
  Grafana --> Prom
  Grafana --> Loki
  Grafana --> Tempo
```

The Docker Compose environment contains 14 containers: the five MiniCommerce services, PostgreSQL, Redis, and the observability components. The local React development server remains separate from the public production build. The public server binds only to loopback and forwards a small read-only route allowlist to NestJS; it does not expose FastAPI directly.

## AI agent architecture and investigation workflow

```mermaid
flowchart TD
  Monitor[Incident monitor and detection rules] --> Incident[Incident with signal and fingerprint]
  Incident --> Graph[LangGraph investigation state graph]
  Query[Operator question or incident context] --> Graph
  Graph --> Gemini[Google Gemini via LangChain]
  Gemini -->|approved tool calls| Tools[Direct LangChain tool registry]
  Tools --> Metrics[Prometheus metrics]
  Tools --> Logs[Loki logs]
  Tools --> Traces[Tempo traces]
  Tools --> Docker[Docker infrastructure inspection]
  Metrics --> Evidence[Evidence records]
  Logs --> Evidence
  Traces --> Evidence
  Docker --> Evidence
  Evidence --> Gemini
  Gemini --> Report[Evidence-referenced report with uncertainty]
  Report --> Policy[Deterministic remediation policy]
  Policy --> Approval{Human approval}
  Approval -->|Reject| Audit[Record decision]
  Approval -->|Approve and revalidate| Executor[Fixed allowlisted command executor]
  Executor --> Verifier[Container and service recovery verification]
  Verifier --> Monitor
```

The agent uses direct LangChain tool integration orchestrated by LangGraph. **MCP is not implemented.** Investigation budgets are bounded in the workflow (up to six model rounds and twelve tool calls). The model may gather evidence and draft a diagnosis, but it does not execute shell or Docker commands. The remediation manager makes the policy decision independently.

## Technology stack

| Technology | Role and reason for use |
|---|---|
| React, TypeScript, Vite, Tailwind CSS | Responsive operator dashboard, typed API integration, and fast local development/builds. |
| NestJS | Validated HTTP gateway between the browser and the local AI engine; centralizes API contracts and errors. |
| Python, FastAPI, Pydantic | Async runtime and typed internal API for monitoring, incidents, investigations, and remediation records. |
| LangGraph and LangChain | Model/tool workflow with explicit state, bounded investigation, and direct registered tool calls. |
| Google Gemini | Language model used to reason over collected evidence and produce an investigation report. |
| Prometheus | Stores and serves application and container metrics for detection, investigation, and dashboards. |
| Grafana Loki and Grafana Tempo | Log aggregation and distributed trace storage/querying. |
| OpenTelemetry and Collector | Standard instrumentation/export path for application metrics and traces. |
| Grafana Alloy | Collects Docker container logs and forwards them to Loki. |
| cAdvisor | Exposes container resource metrics for Prometheus. |
| Docker Compose | Runs the repeatable 14-container application and observability testbed. |
| PostgreSQL and Redis | MiniCommerce relational persistence and product-service cache. |
| Node.js built-in HTTP modules and Cloudflare Tunnel | Serve the public production build on loopback and provide a read-only public route without adding a proxy dependency. |

## MiniCommerce testbed

MiniCommerce is a deliberately small distributed commerce application. Its API Gateway routes requests to User Service, Product Service, Order Service, and Payment Service. The four backend services use PostgreSQL databases; Product Service also uses Redis. OpenTelemetry instrumentation exports application telemetry into the observability stack. The testbed includes fault-injection behavior for controlled experiments; it is a local lab, not a payment platform.

## Observability and anomaly detection

OpenTelemetry sends application metrics and traces to the Collector. The Collector exposes metrics for Prometheus to scrape and exports traces to Tempo. Prometheus also scrapes cAdvisor for container CPU and memory. Alloy discovers the MiniCommerce containers and forwards their logs to Loki. Grafana is provisioned with Prometheus, Loki, and Tempo data sources and a MiniCommerce dashboard.

The AI engine evaluates configured detection rules over infrastructure and telemetry, tracks anomaly confirmations, creates incidents, and monitors recovery. It does not treat a successful liveness response or the presence of telemetry as proof that a business flow works. Six of the 14 containers have no Docker health check, so the inventory distinguishes missing health checks from healthy or unhealthy states.

## Autonomous AI investigation and tool usage

For an incident or an operator-submitted question, the LangGraph workflow invokes Gemini with a registry of direct LangChain tools. Tools query Prometheus metrics, Loki logs, Tempo traces, and Docker infrastructure state. Tool results are recorded as evidence and returned to the model for further reasoning. A final report can cite evidence IDs and state uncertainty. Investigation jobs are asynchronous, persisted, and retrievable from history.

The model output is a hypothesis, not ground truth. A budget-exhausted investigation is not necessarily a complete diagnosis, and correlation in telemetry does not alone prove causation.

## Human-approved remediation and recovery verification

The monitor can propose a limited recovery action for an eligible application-service incident. The policy allowlists services and actions; it constructs fixed Docker Compose commands rather than accepting model-generated shell text. In the integrated monitor, automatic proposals are limited to starting an application container observed in an exited or created state. Remediation is disabled by default and monitoring never starts automatically.

The operator reviews a proposal and submits an explicit approval or rejection. Before execution, the backend validates the approval fingerprint and expiry, checks incident eligibility and current container state, and blocks duplicate execution. The executor does not interpolate an arbitrary command through a shell. Restart recovery does not replay interrupted actions. Execution and verification events are recorded in local JSON/JSONL reports.

Verification checks service/container recovery. It is distinct from the separate MiniCommerce business-flow smoke test. A verified healthy payment container does not by itself prove that an order can be completed.

## Frontend dashboard

The six pages are Overview, Infrastructure, Incidents, AI Investigation, Remediation, and Activity & History. The local dashboard uses the NestJS API at `http://127.0.0.1:4000/api`. Start and stop monitoring, submit an investigation, and remediation decisions require local interactive use. The public build marks itself **Public Demo — Read Only** and hides these mutation controls.

## Experimental results and validation

The final integration experiment deliberately stopped the Payment Service container. The known injected outage was known to the experiment operator. Results recorded for the final frontend experiment were:

| Metric | Baseline | Failure | Recovered |
|---|---:|---:|---:|
| Running containers | 14/14 | 13/14 | 14/14 |
| Healthy containers | 8 | 7 | 8 |
| Active incidents | 0 | 1 | 0 |
| Anomalies | 0 | 1 | 0 |
| Pending approvals | 0 | 1 | 0 |

The experiment demonstrated outage detection, critical incident classification, an asynchronous AI investigation with evidence, a controlled proposal, dashboard-based human approval, Payment Service recovery, automatic incident resolution, and a successful business transaction smoke test. The final investigation took approximately 15 seconds, reached its configured budget, and reported low root-cause confidence. It did **not** definitively establish the underlying cause.

An earlier API-based remediation experiment separately reported approximately **9.51 seconds from approval to verified recovery**. Do not compare that figure with the final frontend investigation duration. The archived [REM-002 record](incidents/REMEDIATION-EXPERIMENTS.md) reports 7.07 seconds for its approval-to-verification interval. These values are kept separate pending confirmation that they refer to distinct runs and measurement boundaries; neither is a general recovery-time benchmark.

Earlier controlled failure experiments covered Payment Service outage, injected latency, injected HTTP errors, PostgreSQL outage, and Product Service CPU stress. See the [incident catalogue](incidents/README.md) and the individual [outage](incidents/INC-001-payment-service-outage.md), [latency](incidents/INC-002-payment-service-latency.md), [HTTP error](incidents/INC-003-payment-service-http-error.md), [PostgreSQL outage](incidents/INC-004-postgresql-outage.md), and [CPU stress](incidents/INC-005-product-service-cpu-stress.md) reports for their observations and limitations.

Public deployment checks recorded a successful Cloudflare Tunnel connection, dashboard load, HTTP 200 from public `GET /api/health`, HTTP 405 from public `POST /api/monitor/stop`, and available backend/AI-engine status. The dashboard displayed read-only mode. Frontend validation passed typecheck, lint, 14 automated tests, and production build. The latest public-server regression suite passed 3 tests covering Cloudflare hostname compatibility, malformed and absolute request targets, traversal, and mutation blocking.

These are small local experiments, not a production benchmark or a general recovery-time guarantee. In the PostgreSQL outage experiment, service processes restarted after an unhandled connection-pool error; the reports identify missing pool-level error handling as an unresolved application defect.

## Repository structure

```text
.
├── ai-engine/             FastAPI runtime, LangGraph workflow, detection, tools, remediation, tests
├── backend/               NestJS API gateway and Jest tests
├── deployment/            Public read-only Node server, regression tests, startup guide
├── frontend/              React dashboard, Vite configuration, frontend tests
├── incidents/             Failure and remediation experiment records
├── infrastructure/        PostgreSQL initialization
├── minicommerce/           Five-service application source
├── observability/          Collector, Prometheus, Loki, Tempo, Alloy, Grafana config
├── docker-compose.yml      Local application and observability stack
└── smoke-test.ps1          MiniCommerce business transaction smoke test
```

## Prerequisites

- Windows 10/11 with Docker Desktop in Linux-container mode and Git.
- Python 3.11.
- Node.js 20.19+ or 22.12+ with npm (the Vite frontend requires a supported modern Node release).
- A Google Gemini API key for AI investigations.
- Cloudflared only if you want to run the public tunnel.

Docker Compose builds the MiniCommerce services from the repository. The Python and Node applications run in separate host terminals and bind to loopback.

## Installation and environment configuration

Clone the repository and open PowerShell at the repository root. Create each local environment file only when it does not already exist; if a file is present, edit it in place and preserve existing values and credentials.

```powershell
if (-not (Test-Path .\ai-engine\.env)) { Copy-Item .\ai-engine\.env.example .\ai-engine\.env }
if (-not (Test-Path .\backend\.env)) { Copy-Item .\backend\.env.example .\backend\.env }
if (-not (Test-Path .\frontend\.env)) { Copy-Item .\frontend\.env.example .\frontend\.env }
```

Edit `ai-engine/.env` and set `GOOGLE_API_KEY` to your own key. Do not paste a real key into source files, issue reports, screenshots, or commits. Keep `API_HOST=127.0.0.1`, `API_PORT=8000`, `NETSENTINEL_REMEDIATION_ENABLED=false`, and the local telemetry URLs unless your local setup differs. The default reports directory is `ai-engine/reports`; `NETSENTINEL_REPORTS_DIR` is an optional override.

The NestJS example sets `HOST=127.0.0.1`, `PORT=4000`, `AI_ENGINE_URL=http://127.0.0.1:8000/internal`, and `FRONTEND_ORIGIN=http://localhost:5173`. The frontend example sets `VITE_API_BASE_URL=http://127.0.0.1:4000/api`. The frontend dev server binds to loopback and is opened as `http://localhost:5173` to match the configured CORS origin.

Python dependencies are described by `ai-engine/requirements.txt`; `ai-engine/requirements.lock.txt` contains the resolved pinned environment used for a repeatable install. Use the lock file below. Node dependencies are installed from each package's lock file with `npm ci`.

## Local startup

Use four PowerShell terminals and leave each running.

**Terminal 1 — Docker Compose and observability (repository root):**

```powershell
docker compose up -d --build
docker compose ps
```

Wait for PostgreSQL and Redis health checks and for the application/telemetry services to start. Grafana is available locally at `http://localhost:3001` using the development credentials in Compose; do not reuse these lab credentials for a public service.

**Terminal 2 — FastAPI and AI engine:**

```powershell
Set-Location .\ai-engine
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.lock.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Set the Gemini key in `ai-engine/.env` before starting this process. Use one Uvicorn worker because monitor and job state are process-local.

**Terminal 3 — NestJS gateway:**

```powershell
Set-Location .\backend
npm ci
npm run start:dev
```

The gateway listens at `http://127.0.0.1:4000/api` and forwards to FastAPI on port 8000.

**Terminal 4 — React development dashboard:**

```powershell
Set-Location .\frontend
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). Monitoring is operator-controlled; it does not start automatically. Remediation remains disabled by default.

To shut down, press `Ctrl+C` in the application terminals. Stop the local Docker stack when desired with `docker compose down` from the repository root. This preserves named volumes; `docker compose down -v` deletes local data and is not needed for normal shutdown.

## Public deployment

The public deployment is a separate production build and server; it does not replace the interactive Vite dashboard. From PowerShell at the repository root:

```powershell
Set-Location .\frontend
$env:VITE_API_BASE_URL = "/api"
$env:VITE_PUBLIC_DEMO = "true"
npm run build
Remove-Item Env:VITE_API_BASE_URL, Env:VITE_PUBLIC_DEMO
Set-Location ..
node .\deployment\public-server.cjs
```

The Node server serves `frontend/dist` at `http://127.0.0.1:8088`. In a fifth terminal, start Cloudflare Quick Tunnel:

```powershell
cloudflared.exe tunnel --url http://127.0.0.1:8088
```

Cloudflared prints the public URL. The submitted URL is [https://cos-kills-double-crops.trycloudflare.com](https://cos-kills-double-crops.trycloudflare.com). Verify the public read-only badge and `GET /api/health`; public mutation requests should be rejected. Keep the workstation, local services, public server, and tunnel process online during the demo. More details are in [deployment/README.md](deployment/README.md).

## Testing

From `frontend/`:

```powershell
npm run typecheck
npm run lint
npm test
npm run build
npm audit
```

From `backend/`:

```powershell
npm test
npm run build
npm audit
```

From `ai-engine/`, with the Python 3.11 virtual environment activated:

```powershell
$env:PYTHONPATH = "."
python tests\api_smoke.py
python tests\remediation_safety.py
python tests\investigation_history_smoke.py
```

These regression tests use isolated report directories and verify that genuine runtime reports remain unchanged. They do not replace the separately documented live infrastructure experiments. Run public-server tests from the repository root:

```powershell
node --test .\deployment\public-server.test.cjs
```

Dependency audit status for this documentation pass is **unverified**: `npm audit` could not reach the npm registry advisory endpoint in the authoring environment for either Node package, and `pip-audit` was not installed. This is not a clean audit result and does not establish that the dependencies have no known vulnerabilities. Run the listed audits in an environment with registry access before submission if possible.

## Security mechanisms and limitations

- Remediation requires explicit human approval. The policy restricts services/actions and builds deterministic allowlisted commands; the LLM cannot execute arbitrary shell or Docker commands.
- Approval fingerprints, expiry, current/canonical incident state, container state, and duplicate execution protections are checked before execution. Restart recovery does not replay an interrupted approved action.
- Recovery checks and JSON/JSONL audit records are retained locally. Local files are not tamper-proof, and there is no distributed or cryptographically protected audit store.
- Operator identity is self-reported; this MVP has no authentication or role-based access control.
- The public demo is read-only, but it exposes sanitized live operational data to anyone with the URL. It omits sensitive free-text reports, raw evidence payloads, operator identities, and command output. It has no login. The Quick Tunnel URL is temporary, has no uptime guarantee, and requires the host laptop to remain online.
- AI conclusions are probabilistic and depend on available telemetry. Investigation budgets can limit completeness; the final investigation described above reached its budget and had low root-cause confidence.
- Automated service recovery verification is separate from business transaction smoke testing. Both are needed to support a stronger recovery claim.
- The MiniCommerce PostgreSQL outage experiment exposed an unresolved connection-pool error-handling defect that caused application container restarts. See [INC-004](incidents/INC-004-postgresql-outage.md).
- This is a local hackathon MVP, not a production-ready enterprise SRE platform. It lacks identity controls, high availability, tamper-proof audit storage, and broad operational coverage.

## Future enhancements

- Add authenticated roles and an independently protected public presentation environment.
- Improve PostgreSQL pool error handling, readiness/dependency signals, and business-level failure metrics.
- Improve anomaly evaluation for isolated HTTP errors, short CPU spikes, and restart behavior.
- Expand cross-signal evaluation and score investigation confidence against confirmed outcomes.
- Add durable, tamper-evident audit storage and multi-process coordination.
- Measure more repeated and controlled recovery runs before making performance comparisons.

## Conclusion

NetSentinel demonstrates a complete, inspectable path from detected anomaly to evidence-based AI investigation, human-controlled recovery, and separate verification of service and business behavior. Its experiments also show why confidence, evidence gaps, and unresolved application defects must remain visible. The project is a bounded hackathon demonstration of safer SRE automation, not a claim of autonomous production operations.
