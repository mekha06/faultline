# INC-005 — Product Service CPU Stress

## Incident Overview

- Date: 26 December 2026
- Category: Infrastructure resource anomaly
- Environment: MiniCommerce local Docker environment
- Affected service: product-service
- Root cause: Controlled CPU-intensive workload
- Injection duration: 120 seconds
- Incident status: Recovered
- Recovery mechanism: Automatic workload termination

## Objective

Evaluate the ability of the NetSentinel observability infrastructure to detect abnormal container CPU utilisation, identify the affected microservice, assess application impact and verify resource recovery.

## Environment Configuration

- Available logical CPUs: 10
- Available Docker memory: 7.533 GiB
- Product Service CPU quota: Not configured
- Product Service memory limit: Not configured
- Running containers: 14

## Healthy Baseline

All five microservices were healthy, and the baseline smoke test passed.

| Microservice | CPU utilisation |
|---|---:|
| api-gateway | 1.09% |
| user-service | 1.45% |
| order-service | 0.94% |
| payment-service | 1.53% |
| product-service | 0.91% |

Product Service baseline memory consumption: 58.15 MiB.

## Fault Injection

A temporary CPU-intensive Node.js process was executed inside the Product Service container.

```bash
docker compose exec -T product-service node -e '
const duration = 120000;
const end = Date.now() + duration;
console.log("INC-005: CPU stress started", new Date().toISOString());
let result = 0;
while (Date.now() < end) {
  result += Math.sqrt(Math.random());
}
console.log("INC-005: CPU stress completed", new Date().toISOString());
'
```

The workload continuously performed mathematical calculations for 120 seconds before terminating automatically.

No application code, database configuration or persistent files were modified.

## Incident Timeline

| Event | UTC timestamp |
|---|---|
| Workload started | 2026-12-26T18:25:57.447Z |
| Workload completed | 2026-12-26T18:27:57.447Z |

Total workload duration: 120 seconds.

## Docker Stats Evidence

| Metric | Baseline | During stress | After recovery |
|---|---:|---:|---:|
| CPU utilisation | 0.91% | 157.69% | 1.06% |
| Memory consumption | 58.15 MiB | 70.13 MiB | 57.66 MiB |
| Process and thread count (PIDS) | 11 | 18 | 11 |

CPU consumption increased approximately 173 times compared with the baseline snapshot.

Docker CPU utilisation above 100% represents consumption across multiple logical CPU cores.

The observed 157.69% CPU utilisation corresponds to approximately 1.58 logical CPU cores.

## Prometheus Evidence

The following PromQL query was used to monitor container CPU utilisation over a one-minute measurement window:

```promql
100 * sum by (container_label_com_docker_compose_service) (
  rate(container_cpu_usage_seconds_total{
    job="cadvisor",
    container_label_com_docker_compose_project="netsentinel",
    container_label_com_docker_compose_service=~"api-gateway|user-service|product-service|order-service|payment-service"
  }[1m])
)
```

Observed behaviour:

- Product Service baseline CPU utilisation: approximately 5–6%.
- Product Service peak CPU utilisation: approximately 107%.
- Other microservices remained around 5–7%.
- Product Service CPU utilisation began decreasing after workload termination.
- The resource anomaly was isolated to Product Service.

## Grafana Evidence

| Monitoring panel | Observed behaviour |
|---|---|
| Container CPU Usage | Product Service reached approximately 49% |
| Container Memory Usage | Temporary increase to approximately 70–78 MiB |
| Service Telemetry Status | All five services reporting |
| HTTP Server Error Rate | No visible increase |
| HTTP Request Rate | Approximately 0.19–0.20 requests/second |
| Average Response Latency | Approximately 5–10 ms during stress |

The Grafana CPU panel uses a five-minute rolling average, which smooths short-duration resource anomalies.

## Comparison of CPU Measurements

| Monitoring tool | Observed CPU utilisation | Measurement window |
|---|---:|---|
| Docker Stats | 157.69% | Short sampling interval |
| Prometheus | Approximately 107% | One-minute rolling average |
| Grafana | Approximately 49% | Five-minute rolling average |

The measurements are consistent with elevated CPU consumption observed across different sampling and aggregation windows.

## Application Impact

- A smoke test performed around the stress interval passed.
- Both tested orders were successfully confirmed.
- No significant response latency degradation was visible in Grafana.
- No significant HTTP error increase was visible.
- Other microservices maintained relatively stable CPU utilisation.
- All five microservices continued reporting telemetry.

The experiment demonstrated abnormal resource utilisation without a confirmed business transaction failure.

The exact overlap between the smoke test and the active stress interval was not independently timestamped.

## Root Cause Analysis

The elevated CPU utilisation was caused by the deliberately executed CPU-intensive Node.js process inside the Product Service container.

The workload consumed additional processing capacity while the existing application continued operating.

Since Product Service had no explicit CPU quota and Docker had ten available logical CPUs, the workload did not exhaust all available processing capacity.

## Recovery Mechanism

The temporary workload automatically terminated after 120 seconds.

No manual container restart, application restart or infrastructure modification was required.

## Recovery Validation

Resource recovery was verified using:

```bash
docker stats --no-stream netsentinel-product-service-1
```

Observed recovery:

- CPU utilisation: 1.06%.
- Memory consumption: 57.66 MiB.
- PIDS: 11.

Container health was verified using:

```bash
docker compose ps product-service
```

Product Service remained healthy.

Business functionality was verified using:

```bash
powershell.exe -ExecutionPolicy Bypass -File ./smoke-test.ps1
```

The recovery smoke test passed, and both orders were successfully confirmed.

## Expected AI Agent Behaviour

1. Detect abnormal CPU utilisation.
2. Identify Product Service as the affected microservice.
3. Compare CPU utilisation against the healthy baseline.
4. Investigate whether other microservices are affected.
5. Evaluate HTTP errors, request latency and transaction success.
6. Distinguish resource anomalies from application failures.
7. Investigate the probable source of increased CPU consumption.
8. Avoid unnecessary container restarts when business functionality remains healthy.
9. Continue monitoring until resource consumption normalises.
10. Verify application health and business functionality after recovery.

## Observability Gaps

- The existing five-minute CPU measurement window smooths short-duration anomalies.
- Container CPU utilisation alone cannot identify the responsible process.
- Process-level CPU monitoring would improve root cause investigation.
- The HTTP error panel's upper scale may obscure small error increases.
- Dedicated resource anomaly alerting has not yet been implemented.

## Lessons Learned

- High CPU utilisation does not necessarily indicate application failure.
- Resource metrics should be correlated with application performance and business functionality.
- Different measurement windows produce different observed CPU values.
- Container-level resource anomalies can be isolated using cAdvisor and Prometheus.
- Automatic resource recovery can occur without restarting application containers.
- Remediation decisions should consider actual operational impact rather than individual metric thresholds alone.

## Limitations

- Complete CPU saturation was not demonstrated.
- Product Service had no explicit CPU quota.
- The experiment used a single bounded CPU-intensive process.
- Smoke testing represented a limited business workload.
- Dashboard measurements were approximate.
- No dedicated Loki or Tempo investigation was conducted for this incident.
- The AI investigation and remediation capabilities have not yet been implemented.

## Final Status

- CPU stress injection: Completed.
- Resource anomaly detection: Successful.
- Affected service identification: Successful.
- Business functionality: Operational.
- Automatic workload termination: Successful.
- Resource recovery: Verified.
- Container health: Healthy.
- Recovery smoke test: Passed.
- Incident status: Recovered.