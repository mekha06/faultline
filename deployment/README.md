# NetSentinel public read only demo

This deployment exposes the built React dashboard through a Cloudflare Tunnel. The Node server binds only to `127.0.0.1:8088`, serves `frontend/dist`, and proxies a fixed allowlist of GET requests to the NestJS gateway at `127.0.0.1:4000`. It does not expose the Python engine directly.

The public server is an additional process. Keep the existing local dashboard at `http://127.0.0.1:5173` running as usual; this build and server do not replace or reconfigure it.

## Prerequisites

- Docker Desktop and the existing NetSentinel services are running.
- The FastAPI engine is listening on `127.0.0.1:8000` and NestJS on `127.0.0.1:4000`.
- Node.js/npm and Cloudflared are installed.
- Run commands from the repository root unless a command says otherwise.

## Build the public frontend

PowerShell:

```powershell
Set-Location .\frontend
npm ci
$env:VITE_API_BASE_URL = "/api"
$env:VITE_PUBLIC_DEMO = "true"
npm run build
Remove-Item Env:VITE_API_BASE_URL, Env:VITE_PUBLIC_DEMO
Set-Location ..
```

Git Bash:

```bash
cd frontend
npm ci
VITE_API_BASE_URL=/api VITE_PUBLIC_DEMO=true npm run build
cd ..
```

The build shows a **Public Demo — Read Only** indicator and hides monitoring, investigation submission, and remediation decision controls. Full interactive remediation is demonstrated in the accompanying video. A user can still open the normal local Vite dashboard separately; public-demo mode is a build-time setting and does not change it.

## Start and verify locally

Start the server in PowerShell:

```powershell
node .\deployment\public-server.cjs
```

It must report `http://127.0.0.1:8088`. In another PowerShell window, check the SPA fallback and read-only API proxy:

```powershell
(Invoke-WebRequest http://127.0.0.1:8088/ -UseBasicParsing).StatusCode
(Invoke-WebRequest http://127.0.0.1:8088/investigations/example -UseBasicParsing).StatusCode
Invoke-RestMethod http://127.0.0.1:8088/api/health
Invoke-RestMethod http://127.0.0.1:8088/api/infrastructure
```

The SPA and unknown detail path return the application shell; API calls return sanitized projections. Mutation methods and API paths outside the allowlist are rejected. Run the isolated mock-upstream tests with:

```powershell
node --test .\deployment\public-server.test.cjs
```

Git Bash equivalents:

```bash
curl -i http://127.0.0.1:8088/
curl -i http://127.0.0.1:8088/investigations/example
curl -i http://127.0.0.1:8088/api/health
curl -i http://127.0.0.1:8088/api/infrastructure
node --test deployment/public-server.test.cjs
```

## Publish with Cloudflare Tunnel

Leave the local server running, then open a separate terminal:

```powershell
cloudflared.exe tunnel --url http://127.0.0.1:8088
```

Git Bash:

```bash
cloudflared tunnel --url http://127.0.0.1:8088
```

Cloudflared prints a temporary `https://…trycloudflare.com` URL. Open that URL in a private browser and verify the read-only badge, route navigation, and live data before sharing it with judges. Keep both the public server and tunnel terminals running for the demo. Quick Tunnel URLs are temporary and are not a stable named-tunnel deployment.

## Shutdown

Press `Ctrl+C` in the Cloudflared terminal, then press `Ctrl+C` in the public-server terminal. This does not stop or alter Docker, FastAPI, NestJS, or the local Vite dashboard.

## Public-data and operational limits

- The proxy accepts GET/HEAD only, rejects unlisted routes and query keys, does not follow upstream redirects, and limits upstream response size, request time, concurrency, and request rate.
- The allowlist covers health, infrastructure, monitor status, the six metric names used by the dashboard, incidents and UUID incident details, investigations and UUID investigation details, and remediation history/UUID detail. There is no public route for monitor start/stop, investigation creation, or remediation decisions.
- Responses are projected field by field. Investigation prompts and report prose, raw evidence payloads, incident free-text details, remediation reasons, operator identities, command text/output, error details, and internal paths are withheld. Sanitized investigation status, timestamps, counts, evidence tool/source identifiers, and success outcomes remain visible.
- Public visitors can see sanitized live infrastructure, incidents, investigation metadata, and remediation history. There is no login or per-judge identity in this deployment. The tunnel protects transport but does not make the dashboard private; share the URL only for the intended demo window.
- This public server cannot start/stop monitoring, submit investigations, or approve/reject remediation, even if a caller manually sends a mutation request. Backend safety controls are unchanged.
- The server is intended for this single workstation and local NestJS gateway, not as a general-purpose reverse proxy or a high-availability deployment.
