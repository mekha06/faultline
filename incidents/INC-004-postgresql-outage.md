# INC-004 — PostgreSQL Outage

## Incident Overview

- Date: 26 December 2026
- Category: Shared dependency failure
- Environment: MiniCommerce local Docker environment
- Primary root cause: Controlled PostgreSQL container shutdown
- Secondary root cause: Unhandled PostgreSQL connection pool error
- Incident status: Recovered
- Application resilience defect status: Fix pending

## Fault Injection

```bash
docker compose stop postgres
```

The PostgreSQL container was stopped to simulate a shared infrastructure dependency failure without deleting persistent database data.

## Observed Symptoms

- All four backend services returned HTTP 200 on `/health`.
- All four backend services returned HTTP 500 on `/ready`.
- Business request GET /products returned HTTP 500.
- All five microservices continued reporting telemetry during the observed monitoring period.
- Database connection timeouts occurred repeatedly.
- All four backend microservices experienced unexpected process termination and container restarts.

## Prometheus Evidence

- HTTP error rate increased to approximately 0.04 requests/second on affected series.
- Average response latency increased to approximately 400–430 ms.
- CPU usage remained relatively stable.
- Memory usage increased across affected services.
- Telemetry reporting status remained green despite operational failures.

## Loki Evidence

Repeated exception:

`Connection terminated due to connection timeout`

Matching log entries:

- Total entries: 238
- Error-level entries: 89
- Unknown-level entries: 149

These entries do not necessarily represent distinct failed requests.

Additional application crash evidence:

- `Unhandled 'error' event`
- `terminating connection due to administrator command`
- `Emitted 'error' event on BoundPool instance`
- PostgreSQL error code: `57P01`
- PostgreSQL error severity: `FATAL`

The unhandled pool error and error code were confirmed across all four backend microservices.

## Tempo Evidence

- Root operation: API Gateway GET /products
- HTTP status: 500
- Total spans: 27
- Total trace duration: 3.97 seconds
- HTTP request duration: 2.01 seconds
- PostgreSQL pool connection duration: 2 seconds
- DNS lookup duration: 3.96 seconds

### Failure Propagation

API Gateway → Product Service → Products.list → PostgreSQL connection pool → Database connection failure.

The PostgreSQL pool connection duration was consistent with the configured connection timeout of 2000 milliseconds.

The DNS lookup span extended beyond the HTTP request duration, contributing to the longer overall trace duration.

## Container Restart Behaviour

| Microservice | Restart count | OOMKilled | Error code |
|---|---:|---|---|
| user-service | 1 | false | 57P01 |
| product-service | 1 | false | 57P01 |
| order-service | 1 | false | 57P01 |
| payment-service | 1 | false | 57P01 |

All four backend microservices experienced unhandled PostgreSQL connection pool errors.

Docker's configured restart policy restarted the terminated application processes.

Uninterrupted application recovery was not demonstrated because backend container restarts occurred.

The OOMKilled state was false for all four containers at inspection.

## Root Cause Analysis

### Primary Root Cause — Infrastructure Failure

The PostgreSQL container was deliberately stopped, making the shared database unavailable to all four backend microservices.

This resulted in:

- Database connection failures.
- Readiness check failures.
- Business transaction failures.
- Increased HTTP error rates.
- Increased response latency.

### Secondary Root Cause — Application Resilience Defect

The shared PostgreSQL connection pool in `minicommerce/libs/common.ts` does not have a registered pool-level error handler.

During PostgreSQL shutdown, existing idle database connections were terminated with error code `57P01`.

The connection pool emitted an error event without a registered handler, causing Node.js processes to terminate.

### Failure Sequence

1. PostgreSQL container stopped.
2. Existing database connections terminated.
3. PostgreSQL emitted error code `57P01`.
4. Database connection pool emitted an error event.
5. The unhandled error caused Node.js processes to terminate.
6. Docker restarted the affected containers.
7. Database readiness checks continued failing while PostgreSQL remained unavailable.
8. PostgreSQL was restored.
9. Application readiness and business operations recovered.

## Remediation

Restore the shared database dependency:

```bash
docker compose start postgres
```

Verify PostgreSQL availability:

```bash
docker compose exec postgres pg_isready
```

No manual microservice restart was required during the recovery procedure.

## Recovery Validation

- PostgreSQL accepting connections.
- All 14 containers running.
- All five microservices healthy.
- All four backend readiness endpoints returned HTTP 200.
- Smoke test passed.
- New order successfully confirmed.
- Application functionality restored.

The infrastructure incident was successfully resolved. However, the underlying application resilience defect remains unresolved.

## Proposed Application Resilience Fix

Register a PostgreSQL pool-level error handler in the shared `common.ts` module and integrate it with the existing structured logging system.

The handler should:

- Handle unexpected idle database client errors.
- Prevent process termination caused by unhandled pool error events.
- Record database connection failures using structured logs.
- Preserve normal error handling for failed database queries.
- Allow applications to recover database connectivity when PostgreSQL becomes available again.

Fix status: Pending implementation.

## Future Fix Validation Criteria

Repeat INC-004 after implementing the proposed fix and verify:

- No unexpected backend container restarts.
- All liveness endpoints remain operational.
- Readiness endpoints correctly report database unavailability.
- Database connection errors are recorded in structured logs.
- Applications recover after PostgreSQL restoration.
- All readiness endpoints return HTTP 200.
- Recovery smoke test passes.
- Container restart counts do not increase.

## Observability Gaps

- Telemetry reporting does not independently establish operational readiness.
- Readiness traffic contributes to HTTP error and latency metrics.
- NestJS exception logs lack structured trace correlation.
- Repeated readiness failures generate considerable log noise.
- Container restart counts are not explicitly monitored in the existing dashboard.
- Shared dependency health is not independently visualised.
- Exact DNS error attributes require further verification.

## Lessons Learned

- Multiple service failures can originate from one shared dependency.
- Liveness does not guarantee operational readiness.
- Telemetry reporting does not guarantee service health.
- Infrastructure failures can expose previously undiscovered application defects.
- Container restart policies can mask underlying application crashes.
- Restarting individual microservices does not resolve an unavailable shared dependency.
- Targeted dependency restoration is preferable to unnecessary service restarts.
- Successful incident recovery does not necessarily mean the underlying application defect has been fixed.
- Metrics, logs and traces provide complementary diagnostic evidence.

## Expected AI Agent Behaviour

1. Detect increased HTTP errors and response latency.
2. Identify simultaneous failures across multiple microservices.
3. Investigate service liveness and readiness.
4. Retrieve database connection error logs.
5. Analyse correlated distributed traces.
6. Identify PostgreSQL as the shared failed dependency.
7. Investigate unexpected container restarts.
8. Identify the unhandled PostgreSQL pool error as a secondary application defect.
9. Distinguish the primary infrastructure failure from secondary application crashes.
10. Recommend targeted PostgreSQL restoration.
11. Verify recovery using readiness checks and business transactions.
12. Recommend a permanent application resilience improvement.

## Outstanding Improvements

- Implement PostgreSQL pool-level error handling.
- Introduce dedicated readiness monitoring.
- Introduce structured exception logging with trace IDs.
- Reduce repetitive readiness error logs.
- Monitor container restart counts.
- Introduce shared dependency health monitoring.
- Verify exact DNS error attributes.
- Verify final Grafana metric normalisation.
- Repeat INC-004 after implementing the resilience fix.

## Limitations

- Exact incident activation and recovery timestamps were not recorded in this report.
- Dashboard measurements are approximate.
- Final Grafana metric normalisation has not been independently verified.
- Uninterrupted application recovery was not demonstrated.
- The proposed application resilience fix has not yet been implemented or tested.

## Final Status

- Infrastructure incident: Recovered.
- Business functionality: Restored.
- Root cause investigation: Completed.
- Secondary application defect: Identified.
- Permanent resilience fix: Pending.
- Incident experiment: Completed.