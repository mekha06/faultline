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
