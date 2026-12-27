# NetSentinel Frontend

The frontend is a local, desktop-first SRE dashboard for the existing NestJS API. It never calls the AI engine directly and never sends Docker commands. Monitoring and remediation require explicit operator actions.

## Requirements

- Node.js 20.19+ or 22.12+ (the checked setup used Node 24.11)
- The NestJS backend at `http://127.0.0.1:4000/api`
- The AI engine and observability services for their live inventory and telemetry data

## Install and run

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Vite binds to `127.0.0.1:5173` and fails if that port is occupied. Set `VITE_API_BASE_URL` in `.env` to a different local NestJS API base URL when needed.

## Validation

```powershell
npm run typecheck
npm run lint
npm test
npm run build
npm audit
```

The telemetry chart stores actual Prometheus query samples only for the current browser session. The available API provides instant queries, so no historical values are synthesized. Activity history is assembled from persisted records and is not a complete audit log. Operator names are self-reported.

## Pages

- Overview: infrastructure and incident KPIs, monitoring controls, service health and live telemetry
- Infrastructure: Docker inventory grouped by application, database and observability services
- Incidents: searchable lifecycle table and per-incident evidence/report detail
- AI Investigation: async query submission, persisted history, report Markdown and expandable evidence
- Remediation: pending operator decisions and retained execution/verification results
- Activity & History: filtered, timestamped events from incident, investigation and remediation records
