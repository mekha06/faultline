# INC-003 — Payment Service HTTP 500 Error

## Incident metadata

- Date: 2026-12-26
- First observed failure: 09:41:09.712 UTC
- Recovery observed: 09:48:46.596 UTC
- Status: Application recovery verified
- Category: Application-level failure
- Environment: MiniCommerce local Docker testbed
- Affected service: payment-service
- Affected endpoint: POST /payments

## Failure injection

HTTP 500 errors were introduced using the reusable fault injection middleware.

Configuration:

- Fault type: http_error
- Status code: 500
- Method: POST
- Endpoint: /payments
- Expiration: 15 minutes
- Health-check endpoints excluded
- Container restart required: No

## Expected behaviour

- Payment Service remains running.
- Payment requests return HTTP 500.
- Payment business logic is bypassed.
- Order Service handles the downstream failure.
- Order status changes to needs_review.
- Smoke test fails.

## Actual behaviour

- Payment Service returned HTTP 500.
- Order status changed to needs_review.
- Smoke test failed as expected.
- API Gateway returned HTTP 201 despite the downstream failure.
- The failed payment request completed in 1.66 ms.

## Observability evidence

### Prometheus and Grafana

- All five microservices continued reporting telemetry.
- CPU usage remained relatively stable.
- No significant latency increase was observed.
- The raw HTTP 500 counter returned a value of 1.
- The five-minute HTTP error rate returned zero.
- The dashboard did not clearly display the isolated error.

### Loki

Structured fault injection log:

- Message: Artificial HTTP error injected
- Level: error
- Service: payment-service
- Fault type: http_error
- Status code: 500
- Method: POST
- Endpoint: /payments

Measured request results:

| Phase | Duration | HTTP status |
|---|---:|---:|
| Before injection | 13.3 ms | 201 |
| During injection | 1.66 ms | 500 |
| After recovery | 11.84 ms | 201 |

### Tempo

- Root operation: API Gateway POST /orders
- Total trace duration: 50.37 ms
- Total spans: 81
- Gateway HTTP status: 201
- Order Service outgoing payment request: 5.19 ms
- Payment Service request: 2.1 ms
- Fault injection middleware: 1.85 ms
- Order database UPDATE: 3.89 ms
- Payment request span marked as Error
- No payment business logic or payment INSERT span visible in the affected payment subtree

## Root cause

The fault injection middleware deliberately returned HTTP 500 before executing normal payment business logic.

Order Service handled the downstream failure by updating the order status to needs_review.

## Remediation procedure

Remove the runtime fault configuration:

`docker compose exec payment-service rm -f /tmp/netsentinel-fault.json`

No container restart is required.

## Recovery evidence

- Payment Service returned HTTP 201.
- Payment request duration returned to 11.84 ms.
- Successful request completion was verified through Loki.

## Observability gaps

- A newly initialized error counter may conceal its first error when using rate-based queries.
- Rolling-window queries may exclude earlier isolated errors.
- The dashboard error rate axis is unsuitable for very low error rates.
- Successful gateway responses can conceal downstream failures.
- Low latency does not necessarily indicate successful business operations.

## Future improvements

- Improve isolated-error detection.
- Introduce business-level failure metrics.
- Improve error rate dashboard scaling.
- Implement error-based alerting.
- Correlate metrics, logs, traces and business outcomes.

## Expected AI agent behaviour

1. Identify application or business failures.
2. Investigate HTTP error counters and structured logs.
3. Retrieve correlated distributed traces.
4. Identify Payment Service as the failed dependency.
5. Locate the middleware responsible for the error.
6. Distinguish application errors from infrastructure outages.
7. Recommend targeted remediation.
8. Verify recovery through successful business transactions.

## Limitations

- Exact fault activation and removal timestamps were not recorded.
- Final container health and recovery smoke test require confirmation.
- Previously failed orders were not automatically reconciled.
- Reliable first-error detection remains unresolved.
- Product reservation occurred before the payment failure and may have persistent side effects.