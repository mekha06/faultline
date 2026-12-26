# NetSentinel — Incident Catalogue

## Overview

This catalogue documents controlled operational failure experiments conducted within the MiniCommerce microservices environment.

The objective is to establish representative incident scenarios for evaluating NetSentinel's future AI-powered incident detection, investigation, root cause analysis and controlled remediation capabilities.

## Test Environment

- Five NestJS microservices
- PostgreSQL
- Redis
- Docker and Docker Compose
- OpenTelemetry
- Prometheus
- Grafana Loki
- Grafana Tempo
- Grafana Alloy
- cAdvisor
- Grafana

## Incident Catalogue

| Incident | Category | Affected component | Status |
|---|---|---|---|
| [INC-001](INC-001-payment-service-outage.md) | Service availability | Payment Service | Recovered |
| [INC-002](INC-002-payment-service-latency.md) | Performance degradation | Payment Service | Recovered |
| [INC-003](INC-003-payment-service-http-error.md) | Application error | Payment Service | Recovered |
| [INC-004](INC-004-postgresql-outage.md) | Shared dependency failure | PostgreSQL and backend services | Recovered |
| [INC-005](INC-005-product-service-cpu-stress.md) | Resource anomaly | Product Service | Recovered |

## Incident Summary

### INC-001 — Payment Service Outage

The Payment Service container was deliberately stopped.

Key observations:

- Order confirmation failed.
- Order processing latency increased.
- Distributed traces identified downstream payment connectivity failure.
- The API Gateway returned HTTP 201 despite the unsuccessful payment operation.

Recovery: Restore Payment Service.

### INC-002 — Artificial Latency

A two-second artificial delay was introduced into Payment Service requests.

Key observations:

- Order processing latency increased significantly.
- Business transactions remained successful.
- Structured logs identified the injected delay.
- Distributed traces isolated the delay to Payment Service middleware.

Recovery: Remove or expire the injected latency configuration.

### INC-003 — HTTP 500 Error

Payment Service was configured to return HTTP 500 for payment requests.

Key observations:

- Payment operations failed.
- Orders entered a needs_review state.
- Structured logs and distributed traces identified the application error.
- Gateway HTTP success did not guarantee business transaction success.

Recovery: Remove the injected HTTP error configuration.

### INC-004 — PostgreSQL Outage

The shared PostgreSQL container was deliberately stopped.

Key observations:

- All four backend readiness endpoints returned HTTP 500.
- Business requests failed.
- Database connection timeouts were observed.
- All four backend containers restarted.
- An unhandled PostgreSQL connection pool error was identified across all four backend services.
- PostgreSQL error code 57P01 was confirmed.

Recovery: Restore PostgreSQL.

Outstanding defect: Missing PostgreSQL pool-level error handling in the shared application module.

### INC-005 — Product Service CPU Stress

A temporary CPU-intensive process was executed inside Product Service for 120 seconds.

Key observations:

- Docker Stats CPU utilisation increased from 0.91% to 157.69%.
- Prometheus recorded approximately 107% CPU utilisation using a one-minute window.
- Grafana recorded approximately 49% CPU utilisation using a five-minute window.
- No significant application performance degradation was observed.
- Smoke tests passed.
- CPU utilisation returned to 1.06% after workload termination.

Recovery: Automatic workload termination.

No container restart was required.

## Diagnostic Coverage

| Capability | Representative incidents |
|---|---|
| Service availability investigation | INC-001 |
| Performance degradation investigation | INC-002 |
| Application error investigation | INC-003 |
| Shared dependency investigation | INC-004 |
| Unexpected process crash investigation | INC-004 |
| Resource anomaly investigation | INC-005 |
| Distributed trace analysis | INC-001–004 |
| Log-based investigation | INC-002–004 |
| Business transaction validation | INC-001–005 |
| Recovery verification | INC-001–005 |
| Avoidance of unnecessary remediation | INC-005 |

## Key Experimental Findings

1. HTTP success does not guarantee business transaction success.
2. Service liveness does not guarantee operational readiness.
3. Telemetry reporting does not guarantee application health.
4. Shared dependency failures can affect multiple microservices simultaneously.
5. Infrastructure failures can expose underlying application defects.
6. Container restart policies can mask application process crashes.
7. High CPU utilisation does not necessarily indicate application failure.
8. Metric aggregation windows influence anomaly visibility.
9. Effective incident investigation requires correlation across multiple evidence sources.
10. Remediation should target the probable root cause rather than individual symptoms.

## Known Issues and Technical Debt

- Missing PostgreSQL pool-level error handler.
- Limited readiness and dependency monitoring.
- Incomplete structured exception logging.
- Lack of explicit container restart monitoring.
- HTTP error rate visualisation limitations.
- Five-minute metric aggregation may obscure short-duration anomalies.
- Limited process-level resource visibility.
- Dedicated anomaly alerting not yet implemented.
- Potential cAdvisor resource overhead requires further investigation.

## AI Agent Evaluation Strategy

The documented incidents will serve as reference scenarios for evaluating the future NetSentinel AI investigation engine.

Evaluation criteria:

- Incident detection.
- Affected service identification.
- Evidence retrieval.
- Root cause identification.
- Evidence-supported diagnostic reasoning.
- Appropriate remediation recommendations.
- Avoidance of unnecessary or unsafe actions.
- Recovery verification.
- Incident report generation.

These reports provide reference findings for evaluation and are not necessarily machine learning training data.

## Scope and Limitations

Five representative failure scenarios were selected for the initial proof of concept.

Dedicated memory pressure and additional cascading failure experiments have been deferred to future development.

The CPU stress experiment demonstrated elevated resource utilisation rather than complete CPU saturation.

All investigations and recovery procedures in this phase were performed manually. Autonomous AI investigation and remediation remain subsequent implementation milestones.

The experiments were conducted in a controlled local Docker environment and do not establish production-grade reliability.

## Final Status

- Incident scenarios tested: 5
- Incidents recovered: 5
- Individual incident reports: 5
- Observability validation: Completed
- Controlled failure experiments: Completed
- AI investigation engine: Pending
- Controlled autonomous remediation: Pending