
# NetSentinel — Controlled Remediation Experiments

## 1. Overview

This document records the controlled remediation experiments conducted
during Stage 5 of the NetSentinel project.

NetSentinel is an AI-powered Site Reliability Engineering (SRE) system
designed to monitor infrastructure, detect operational failures,
investigate incidents, recommend remediation, and execute approved
recovery actions under controlled human oversight.

The experiments validate the transition from read-only AI investigation
to controlled infrastructure recovery.

- Experiment date: December 27, 2026
- Environment: Local Docker Desktop
- Test application: MiniCommerce
- Git branch: feature/controlled-remediation
- Target release: v0.5.0
- Target service: payment-service

All timestamps in this document are recorded in UTC.

---

## 2. Experiment Objectives

The primary objectives were to validate:

1. Automatic detection of infrastructure failures.
2. Autonomous AI-based incident investigation.
3. Deterministic remediation action selection.
4. Remediation policy enforcement.
5. Mandatory human approval before execution.
6. Prevention of execution following human rejection.
7. Execution of approved Docker commands.
8. Container health and application readiness verification.
9. Independent incident resolution through continuous monitoring.
10. Persistent remediation and audit record generation.

---

## 3. Test Environment

### 3.1 MiniCommerce Application

The MiniCommerce test application consists of five microservices:

- API Gateway
- User Service
- Product Service
- Order Service
- Payment Service

Supporting infrastructure:

- PostgreSQL
- Redis

### 3.2 Observability Infrastructure

- Prometheus — Metrics collection
- Grafana Loki — Log aggregation
- Grafana Tempo — Distributed tracing
- OpenTelemetry Collector — Telemetry processing
- Grafana Alloy — Container log collection
- cAdvisor — Container resource monitoring
- Grafana — Observability visualization

The complete environment consists of 14 Docker containers.

### 3.3 AI Investigation Engine

- Python
- LangChain
- LangGraph
- Google Gemini
- Pydantic
- Prometheus investigation tools
- Loki investigation tools
- Tempo investigation tools
- Docker infrastructure investigation tools

### 3.4 Controlled Remediation Components

- Remediation policy
- Approval manager
- Controlled command executor
- Recovery verifier
- Audit logger
- Remediation manager
- Incident monitor integration

---

## 4. Controlled Remediation Architecture

The remediation workflow follows a controlled sequence:

```mermaid
flowchart TD
    A[Continuous Infrastructure Monitoring] --> B[Incident Detection]
    B --> C[AI Investigation]
    C --> D[Evidence-Based Investigation Report]
    D --> E[Deterministic Remediation Proposal]
    E --> F[Remediation Policy Validation]
    F --> G{Human Approval}
    G -->|Rejected| H[Block Execution]
    H --> I[Record Rejection]
    G -->|Approved| J[Validate Approval and Container State]
    J --> K[Execute Approved Command]
    K --> L[Recovery Verification]
    L --> M{Recovery Verified}
    M -->|Yes| N[Record Successful Remediation]
    M -->|No| O[Record Verification Failure]
    I --> P[Resume Monitoring]
    N --> P
    O --> P
    P --> Q[Independent Incident Resolution]
    Q --> A
```

The AI investigation engine does not directly execute infrastructure
commands.

The remediation manager independently selects a supported action
according to deterministic rules and validates it against the
remediation policy.

---

## 5. Safety Controls

The following safety controls were implemented during Stage 5:

- Explicit allowlist of supported application services.
- Explicit allowlist of remediation actions.
- Mandatory human approval before execution.
- Approval fingerprint validation.
- Approval expiration checks.
- Duplicate execution prevention within the running process.
- Container state validation before execution.
- Fixed Docker command construction.
- Command execution without shell interpolation.
- Command execution timeout.
- Recovery verification before declaring remediation successful.
- Persistent remediation snapshots and audit events.

Supported remediation actions:

| Action | Purpose |
|---|---|
| start_service | Start an existing stopped application container |
| restart_service | Restart an allowed running application container |
| clear_injected_fault | Remove the supported Payment Service fault configuration |

The integrated automatic monitor currently proposes start_service
for supported application containers observed in an exited or
created state.

Other supported actions are not automatically proposed by the
monitor in the current MVP.

PostgreSQL, Redis, and observability infrastructure are excluded
from the remediation service allowlist.

---

## 6. Baseline Validation

Before live remediation testing, the environment was validated.

| Parameter | Baseline |
|---|---|
| Running containers | 14/14 |
| Healthy application containers | 5/5 |
| Monitoring interval | 30 seconds |
| Conditions checked | 29 |
| Active anomalies | 0 |
| Active incidents | 0 |
| Application smoke test | Passed |

Controlled remediation mode was enabled using:

```bash
NETSENTINEL_REMEDIATION_ENABLED=true python -m app.detection.monitor
```

---

## 7. Experiment REM-001 — Human Rejection

### 7.1 Objective

Validate that NetSentinel detects and investigates a real
infrastructure failure but does not execute remediation when
the human operator rejects the proposed action.

### 7.2 Failure Injection

Payment Service was deliberately stopped using:

```bash
docker compose stop payment-service
```

The container entered an exited state with exit code 137.

The deliberate stop command was the known experiment trigger.
The exact reason for the final SIGKILL-related exit code was
not independently established.

### 7.3 Incident Details

| Parameter | Value |
|---|---|
| Experiment ID | REM-001 |
| Service | payment-service |
| Detection rule | service_unavailable |
| Severity | Critical |
| Container state | Exited |
| Exit code | 137 |
| Container termination | 05:55:29.740 UTC |
| Incident detection | 05:55:48.075 UTC |
| Detection delay | Approximately 18.34 seconds |

Incident ID:

```text
94909d80-857a-4519-92d1-e0ba01885ceb
```

Investigation ID:

```text
a0a62f8d-a0f3-4cec-a0d3-68b243816dc4
```

Remediation ID:

```text
d5a2aaa0-f4d8-4847-8e78-c436fcfeafd3
```

### 7.4 AI Investigation

The AI investigation collected six evidence records covering:

- Docker container state
- Container health information
- Container memory metrics
- Recent application logs
- Error and exception log searches

The investigation correctly identified Payment Service as
unavailable and recognized uncertainty regarding the exact
termination mechanism.

The investigation reported medium confidence and completed
with status budget_exhausted.

The report included an unsupported possibility that Docker
health check failures triggered container termination.

### 7.5 Proposed Remediation

The deterministic remediation manager selected:

```text
Action: start_service
Service: payment-service
```

Proposed command:

```bash
docker compose -p netsentinel start payment-service
```

### 7.6 Human Decision

| Parameter | Value |
|---|---|
| Operator | Mekha |
| Decision | REJECT |
| Rejection reason | Controlled rejection experiment |
| Rejection timestamp | 05:57:51.164 UTC |

The remediation request entered the rejected state.

Observed output:

```text
Remediation rejected.
AUDIT | remediation_rejected | ... | rejected
REMEDIATION NOT EXECUTED | payment-service | rejected
```

### 7.7 Rejection Verification

Docker independently confirmed that Payment Service remained
stopped after rejection.

The incident monitor continued reporting:

```text
Anomalies: 1
Active incidents: 1
```

No duplicate approval requests were observed during the
subsequent monitoring cycles.

The persistent remediation record contained:

```json
{
  "status": "rejected",
  "approved_by": null,
  "approved_at": null,
  "approval_fingerprint": null,
  "rejected_by": "Mekha",
  "rejection_reason": "Controlled rejection experiment",
  "execution_started_at": null,
  "execution_completed_at": null,
  "execution_result": null,
  "verification_result": null,
  "error": null
}
```

These fields were consistent with the observed rejection
and absence of remediation execution.

### 7.8 Manual Recovery

Payment Service was manually restored using:

```bash
docker compose start payment-service
```

NetSentinel observed two consecutive recovery confirmation
cycles and resolved the incident.

| Parameter | Value |
|---|---|
| Incident detection | 05:55:48.075 UTC |
| Incident resolution | 06:00:27.094 UTC |
| Incident duration | 279.02 seconds |
| Recovery method | Manual restoration |
| Recovery confirmation cycles | 2 |
| Final incident status | Resolved |
| Final remediation status | Rejected |

A separate post-recovery smoke test result for REM-001
was not captured in the experiment evidence reviewed.

### 7.9 Audit Events

The following three audit events were recorded:

1. remediation_proposed
2. approval_requested
3. remediation_rejected

No execution or verification events were recorded for
this remediation request.

### 7.10 Experiment Result

**PASS**

The experiment demonstrated that human rejection prevented
automatic remediation execution and that the incident could
subsequently be resolved through manual intervention.

---

## 8. Experiment REM-002 — Human-Approved Autonomous Recovery

### 8.1 Objective

Validate the complete controlled remediation workflow,
including human approval, automatic command execution,
recovery verification, and independent incident resolution.

### 8.2 Failure Injection

After the previous incident was resolved, a fresh Payment
Service outage was introduced using:

```bash
docker compose stop payment-service
```

NetSentinel detected the new outage and generated a new
incident and remediation request.

### 8.3 Incident Details

| Parameter | Value |
|---|---|
| Experiment ID | REM-002 |
| Service | payment-service |
| Detection rule | service_unavailable |
| Severity | Critical |
| Container state | Exited |
| Exit code | 137 |
| Incident detection | 06:01:29.856 UTC |

Incident ID:

```text
b047ca03-8939-4a93-8017-c5943a88828c
```

Investigation ID:

```text
80f58fc9-e4f7-4e7a-b9ce-c7778ca6d857
```

Remediation ID:

```text
68a1700c-6a72-4bd9-bc70-c0ae54195fb8
```

### 8.4 AI Investigation

The AI investigation report referenced twelve evidence
records covering:

- Docker container state and inspection
- Container health information
- OOM termination status
- CPU utilization
- Memory utilization
- HTTP request rate
- HTTP error rate
- Payment Service logs
- Order Service logs
- Distributed traces

The investigation correctly identified the stopped
Payment Service container.

The report indicated that Docker inspection returned:

```text
exit_code: 137
oom_killed: false
```

The investigation completed with status budget_exhausted
and reported medium confidence.

However, it incorrectly attributed the probable termination
cause to failed health checks or orchestration behavior.

The known experiment trigger was a deliberate Docker stop
command. Docker Compose does not normally terminate a
container solely because its health status becomes unhealthy.

The absence of observed HTTP errors and error traces was
also insufficient to establish zero user impact.

### 8.5 Remediation Proposal

The AI report recommended restarting Payment Service.

The deterministic remediation manager independently
selected the more appropriate action for an existing
stopped container:

```text
Action: start_service
Service: payment-service
```

Approved command:

```bash
docker compose -p netsentinel start payment-service
```

This demonstrated the separation between probabilistic
AI reasoning and deterministic infrastructure execution.

### 8.6 Human Approval

| Parameter | Value |
|---|---|
| Operator | Mekha |
| Decision | APPROVE |
| Approval timestamp | 06:02:27.716 UTC |
| Approval fingerprint | Recorded |

The approved remediation request proceeded through the
controlled execution pipeline.

### 8.7 Automatic Execution

The approved Docker command was executed automatically.

No manual service start was performed during this
recovery experiment.

Execution result:

```json
{
  "success": true,
  "command": [
    "docker",
    "compose",
    "-p",
    "netsentinel",
    "start",
    "payment-service"
  ],
  "return_code": 0,
  "duration_seconds": 0.594
}
```

Docker confirmed that the Payment Service container
was successfully started.

### 8.8 Recovery Verification

NetSentinel performed two verification attempts.

| Verification condition | Attempt 1 | Attempt 2 |
|---|---|---|
| Container running | True | True |
| Container healthy | False | True |
| Application ready | Not verified | True |
| Docker health status | Starting | Healthy |
| Verification result | Retry | Passed |

The second verification attempt confirmed:

```text
/health: 200
/ready: 200
```

Recovery verification completed successfully.

| Parameter | Value |
|---|---|
| Verification attempts | 2/12 |
| Verification duration | 6.14 seconds |
| Final verification result | Success |
| Remediation status | Succeeded |
| Recovery verified at | 06:02:34.787 UTC |

The automated verifier did not execute the complete
MiniCommerce business workflow.

Accordingly, the remediation record correctly retained:

```json
{
  "business_flow_verified": false
}
```

### 8.9 Independent Infrastructure Validation

Docker container status was independently checked
following successful remediation.

| Parameter | Result |
|---|---|
| Running containers | 14/14 |
| Healthy application containers | 5/5 |
| Stopped containers | 0 |
| Payment Service | Running and healthy |

All expected containers were running.

Not every observability container has a configured
Docker health check.

### 8.10 Business Functionality Validation

The MiniCommerce smoke test was executed separately:

```powershell
powershell.exe -ExecutionPolicy Bypass -File ./smoke-test.ps1
```

Observed result:

```text
Smoke test passed
```

The output included two confirmed business results.

This independently demonstrated recovery of the tested
MiniCommerce business functionality.

### 8.11 Automatic Incident Resolution

Following successful remediation, the incident monitor
resumed continuous monitoring.

Two consecutive recovery confirmation cycles completed.

Observed output:

```text
RECOVERY PENDING | service_unavailable:payment-service | 1/2

RECOVERY PENDING | service_unavailable:payment-service | 2/2

INCIDENT RESOLVED | b047ca03-8939-4a93-8017-c5943a88828c | payment-service
```

Subsequent monitoring cycles reported:

```text
Checked: 29
Anomalies: 0
Active incidents: 0
```

Final incident status:

```text
resolved
```

Final remediation status:

```text
succeeded
```

### 8.12 Audit Events

The following seven audit events were recorded:

1. remediation_proposed
2. approval_requested
3. remediation_approved
4. execution_requested
5. execution_completed
6. verification_started
7. remediation_succeeded

The audit sequence confirmed that approval preceded
execution and execution preceded recovery verification.

### 8.13 Experiment Result

**PASS**

The experiment successfully demonstrated the complete
human-approved autonomous recovery workflow using
real local Docker infrastructure.

---

## 9. Performance Evaluation

### 9.1 Incident Duration

| Metric | REM-001 | REM-002 |
|---|---:|---:|
| Incident duration | 279.02 s | 127.85 s |
| Recovery method | Manual | Autonomous |
| Human decision | Rejected | Approved |
| Final incident status | Resolved | Resolved |

Incident duration is measured from incident detection
to formal incident resolution.

The observed incident duration was approximately 54.2%
shorter in REM-002.

This is a descriptive comparison of two experiments,
not a controlled performance benchmark. Human decision
times and recovery conditions differed.

### 9.2 Autonomous Recovery Measurements

| Metric | Duration |
|---|---:|
| Detection to remediation proposal | 19.30 s |
| Human approval waiting time | 38.56 s |
| Docker command execution | 0.594 s |
| Recovery verification | 6.14 s |
| Approval to verified recovery | 7.07 s |
| Verified recovery to incident resolution | 62.92 s |
| Total incident duration | 127.85 s |

Human approval waiting time is measured from remediation
request creation to recorded approval.

The measurements demonstrate that the approved recovery
operation completed within seconds in this experiment.

Formal incident resolution required additional monitoring
cycles to confirm that the detected condition had cleared.

These results do not establish general production
recovery-time guarantees.

---

## 10. Persistent Audit Validation

Remediation records were stored under:

```text
ai-engine/reports/remediation/
```

Generated files:

```text
d5a2aaa0-f4d8-4847-8e78-c436fcfeafd3.json
68a1700c-6a72-4bd9-bc70-c0ae54195fb8.json
audit-events.jsonl
```

Incident records were stored under:

```text
ai-engine/reports/incidents/
```

The following validation checks passed:

| Validation | Result |
|---|---|
| Remediation audit directory exists | PASS |
| Rejected remediation file exists | PASS |
| Successful remediation file exists | PASS |
| Audit event history exists | PASS |
| Rejected remediation content validated | PASS |
| Successful remediation content validated | PASS |
| Chronological audit sequence validated | PASS |
| Incident and remediation records cross-checked | PASS |

All ten expected audit events were present.

Incident IDs, investigation IDs, remediation IDs,
service names, actions, and final statuses were
consistent across the reviewed records.

The approval fingerprint was present in the successful
record but was not independently recalculated during
this audit inspection.

The raw investigation evidence files were not independently
cross-checked against every claim in the AI reports.

---

## 11. Automated Test Coverage

The Stage 5 automated smoke test suite previously passed
49 test cases.

| Test module | Passed |
|---|---:|
| Remediation policy | 7 |
| Controlled executor | 8 |
| Human approval | 8 |
| Recovery verification | 8 |
| Remediation manager | 10 |
| Monitor integration | 8 |
| Total | 49 |

The tests cover policy enforcement, approval requirements,
request consistency, duplicate prevention, execution
handling, verification behavior, and monitor integration.

The automated tests are complemented by the two live
Docker remediation experiments.

A final regression run is required before creating
the v0.5.0 release checkpoint.

---

## 12. Final Experiment Comparison

| Validation | REM-001 | REM-002 |
|---|---|---|
| Automatic incident detection | PASS | PASS |
| AI investigation report | PASS | PASS |
| Correct remediation proposal | PASS | PASS |
| Human decision recorded | PASS | PASS |
| Approval gate respected | PASS | PASS |
| Automatic execution | Blocked | Successful |
| Recovery method | Manual | Autonomous |
| Automated recovery verification | Not applicable | PASS |
| Post-recovery business smoke test | Not recorded | PASS |
| Independent incident resolution | PASS | PASS |
| Persistent remediation record | PASS | PASS |
| Chronological audit validation | PASS | PASS |
| Incident record consistency | PASS | PASS |
| Overall experiment result | PASS | PASS |

---

## 13. Key Findings

### 13.1 Human Oversight

Human rejection successfully prevented automatic
infrastructure execution in the tested scenario.

Human approval permitted the approved recovery action
to proceed through the controlled execution pipeline.

### 13.2 Separation of AI and Execution

AI-generated investigation reports contained useful
operational findings but also unsupported causal claims.

The deterministic remediation manager selected an
appropriate recovery action independently of the
AI-generated command recommendation.

This separation reduced the risk of executing unsuitable
AI-generated infrastructure commands.

### 13.3 Recovery Verification

A successful Docker command did not immediately result
in a successful remediation status.

The recovery verifier waited until the container was
healthy and application health and readiness endpoints
returned successful responses.

### 13.4 Independent Incident Resolution

Remediation status and incident status are separate.

REM-001 demonstrated that a rejected remediation can
coexist with a resolved incident after manual recovery.

REM-002 demonstrated that successful remediation is
followed by independent monitoring confirmation.

### 13.5 Auditability

The reviewed persistent records provided traceability
between the incident, investigation, remediation request,
human decision, execution result, and recovery outcome.

---

## 14. Known Limitations

### 14.1 AI Investigation Accuracy

- Exact root cause attribution remains imperfect.
- Both investigations reached their configured budgets.
- AI reports included unsupported health-check
  termination hypotheses.
- Absence of observed errors does not establish
  absence of user impact.
- Host-level Docker and kernel events are not available
  through the current investigation tools.

### 14.2 Human Approval

- Operator identity is self-reported.
- Authentication and role-based authorization are
  not implemented.
- Approval fingerprints provide request consistency
  checking, not authenticated human signatures.
- Monitoring waits while terminal approval is pending.
- Approval expiration is enforced during execution
  validation rather than by a timed terminal prompt.

### 14.3 Remediation Execution

- Live execution validation covers Payment Service
  start_service recovery only.
- Restart and fault-clearing actions have not been
  validated through equivalent live experiments.
- Duplicate prevention is currently process-local.
- Approval is not bound to an immutable container identity.
- A container state change between validation and
  execution remains possible.
- Docker access is not isolated as a production-grade
  security boundary.

### 14.4 Recovery Verification

- Automated verification covers container health and
  application readiness.
- Complete business workflow verification is separate.
- Recovery verification uses a bounded attempt count
  rather than a strict end-to-end wall-clock deadline.
- A successful verification sample does not establish
  long-term service stability.

### 14.5 Incident Monitoring

- Active incident state is maintained in memory.
- Active incidents are not restored after process restart.
- Investigation and remediation can delay monitoring.
- Related incidents are not yet grouped into a single
  dependency-aware incident.

### 14.6 Audit Storage

- Audit records use local JSON and JSONL files.
- Records are not tamper-proof.
- Persistence is not transactionally crash-safe.
- The rejection audit event does not directly include
  the rejecting operator identity.
- The rejecting operator is recorded in the associated
  remediation snapshot.

### 14.7 Evaluation Scope

- Experiments were conducted in a local test environment.
- Only two live remediation experiments were conducted.
- Performance results are not statistically representative.
- Production reliability and security guarantees have
  not been established.

---

## 15. Future Improvements

The following improvements are recommended:

1. Authenticated operator identities.
2. Role-based access control.
3. Web-based remediation approval.
4. Non-blocking approval and monitoring workflows.
5. Database-backed incident and remediation persistence.
6. Durable duplicate execution prevention.
7. Tamper-evident audit storage.
8. Stronger container identity and execution validation.
9. Docker event and host-level diagnostic integration.
10. Improved evidence-grounded AI root cause analysis.
11. Automated end-to-end business recovery verification.
12. Dependency-aware incident correlation.
13. Additional live remediation experiments.
14. Recovery failure and rollback handling.
15. Production-grade execution isolation.

---

## 16. Conclusion

Stage 5 successfully demonstrated controlled remediation
within the NetSentinel local MVP.

The system detected actual infrastructure failures,
performed autonomous AI investigation, generated
policy-controlled remediation proposals, respected
human decisions, executed an approved recovery action,
verified service readiness, and independently resolved
incidents through continuous monitoring.

Both live remediation experiments passed.

The results establish a functional foundation for
human-supervised autonomous Site Reliability Engineering.

The next development stage will introduce a backend API
to expose monitoring, investigation, incident management,
and controlled remediation capabilities to external
interfaces.

Production deployment requires addressing the documented
security, persistence, concurrency, and evaluation
limitations.

---

End of document.
