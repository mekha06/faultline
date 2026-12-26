# INC-002 — Payment Service Latency

## Incident metadata

- Date: 2026-12-26
- First observed affected request: 09:18:51.225 UTC
- Recovery observed: 09:29:57.727 UTC
- Status: Latency recovery verified
- Category: Performance degradation
- Environment: MiniCommerce local Docker testbed
- Affected service: payment-service
- Affected endpoint: POST /payments

## Failure injection

Artificial latency was introduced using the reusable fault injection middleware.

Configuration:

- Delay: 2000 ms
- HTTP method: POST
- Expiration: 15 minutes
- Container restart required: No

## Expected behaviour

- Payment Service remains operational.
- Order processing becomes slower.
- Orders continue to be confirmed.
- HTTP requests remain successful.

## Actual behaviour

- Smoke test passed during fault injection.
- Orders were successfully confirmed.
- Payment Service response latency increased significantly.
- HTTP status remained 201.
- Latency propagated upstream to Order Service and API Gateway.

## Observability evidence

### Prometheus and Grafana

- Average response latency increased from approximately 2–5 ms to 40–45 ms.
- All five services continued reporting telemetry.
- HTTP 5xx error rate remained near zero.
- CPU usage remained relatively stable.

### Loki

Structured warning:

- Message: Artificial latency injected
- Service: payment-service
- Level: warn
- Fault type: latency
- Delay: 2000 ms
- Method: POST
- Endpoint: /payments

Measured request durations:

| Phase | Duration | HTTP status |
|---|---:|---:|
| Before injection | 14.07 ms | 201 |
| During injection | 2019.03 ms | 201 |
| After recovery | 8.45 ms | 201 |

Latency increased approximately 143.5 times and decreased by 99.58% after recovery.

### Tempo

- Root operation: API Gateway POST /orders
- Total trace duration: 2.07 seconds
- Total spans: 88
- Order Service outgoing POST: 2.02 seconds
- Fault injection middleware: 2 seconds
- Payment request handler: 14.49 ms
- Payment business logic: 13.79 ms
- Payment database INSERT: 11.88 ms

Approximately 96.6% of the total transaction duration was attributable to the injected delay.

## Root cause

The fault injection middleware introduced a two-second asynchronous delay in Payment Service before normal business logic execution.

The delay propagated upstream to Order Service and API Gateway.

## Remediation procedure

Remove the runtime fault configuration:

`docker compose exec payment-service rm -f /tmp/netsentinel-fault.json`

No container restart is required.

## Recovery evidence

- Payment Service response latency returned to 8.45 ms.
- The recovered payment request returned HTTP 201.
- Performance recovery was verified through Loki.

## Observability gaps

- Average latency can conceal individual slow transactions.
- HTTP error rates cannot detect successful but slow requests.
- Health-check traffic can dilute business transaction latency metrics.
- Telemetry reporting does not independently establish service health.

## Future improvements

- Introduce P95 and P99 latency monitoring.
- Separate health-check and business transaction metrics.
- Implement latency-based alerting.
- Add explicit fault activation and deactivation audit events.

## Expected AI agent behaviour

1. Detect increased response latency.
2. Identify affected upstream and downstream services.
3. Investigate structured application logs.
4. Retrieve correlated distributed traces.
5. Identify the exact slow middleware or operation.
6. Recommend targeted remediation instead of unnecessary container restarts.
7. Verify recovery using fresh transaction latency measurements.

## Limitations

- Exact fault activation and removal timestamps were not captured.
- Container health and configuration removal require final terminal verification.
- Recovery smoke test output has not yet been reviewed.
- The observed memory increase across services was not conclusively explained.