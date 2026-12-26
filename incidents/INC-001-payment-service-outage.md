# INC-001 — Payment Service Outage

## Incident metadata

- Date: 2026-12-26
- Start time: 08:54:29 UTC
- Status: Resolved
- Category: Service availability failure
- Environment: MiniCommerce local Docker testbed
- Affected service: payment-service

## Failure injection

```bash
docker compose stop payment-service
```

## Expected behaviour

Order processing should be affected when Payment Service becomes unavailable.

## Actual behaviour

- Payment Service container stopped.
- API Gateway remained operational.
- Order creation returned HTTP 201.
- Order status changed to `needs_review`.
- Smoke test failed because the order was not confirmed.

## Observability evidence

### Prometheus and Grafana

- Average response latency increased.
- Payment Service CPU, memory and request-rate metrics were affected.
- HTTP 5xx error rate remained near zero.
- Service Telemetry Status continued displaying Reporting during the outage.

### Loki

- Service: order-service
- Method: POST
- Endpoint: /orders
- HTTP status: 201
- Log level: info
- Healthy request duration: 103.31 ms
- Affected request duration: 4034.59 ms
- Observed latency increase: approximately 39.1 times

### Tempo

- Root operation: API Gateway POST /orders
- Total trace duration: approximately 4.05 seconds
- Total spans: 71
- Failed operation: Order Service outgoing POST
- Failed span duration: 3.98 seconds
- Span status: Error
- Error type: ENOTFOUND
- Error message: getaddrinfo ENOTFOUND payment-service

## Root cause

Payment Service was deliberately stopped, resulting in a DNS resolution failure when Order Service attempted to communicate with it.

## Remediation

```bash
docker compose start payment-service
```

## Recovery verification

- Payment Service container became healthy.
- Smoke test passed.
- New orders were successfully confirmed.
- Grafana metrics showed recovery.

## Observability gaps

1. Metric presence does not reliably indicate service availability.
2. HTTP success codes can conceal business-level failures.
3. HTTP-based log severity does not capture all internal failures.
4. Rolling-average latency can return to normal even while an outage persists.

## Future improvements

- Implement reliable service availability monitoring.
- Introduce business-level failure metrics.
- Add structured dependency failure logs.
- Correlate infrastructure, application and business health signals.

## Limitations

- Exact recovery timestamp was not recorded.
- Previously created needs_review orders were not reconciled.
- Exit code 137 requires separate shutdown investigation.

## Expected AI agent behaviour

1. Detect abnormal latency or service availability.
2. Investigate affected application logs.
3. Retrieve and analyse distributed traces.
4. Identify Payment Service as the failed dependency.
5. Correlate ENOTFOUND with container availability.
6. Recommend restarting Payment Service with appropriate approval.
7. Verify recovery through health checks and business transactions.