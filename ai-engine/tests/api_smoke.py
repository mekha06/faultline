import asyncio
import hashlib
import json
import time
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.runtime import Runtime, utc_now
from app.main import create_app
from app.schemas.incident import DetectionSignal, Incident
from app.schemas.remediation import RemediationRequest


REAL_REPORTS = Path(__file__).resolve().parents[1] / "reports"
PLACEHOLDER_INVESTIGATION_ID = "00000000-0000-4000-8000-000000000001"


def report_snapshot(root: Path) -> dict[str, str]:
    if not root.exists():
        return {}
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(item for item in root.rglob("*") if item.is_file())
    }


def add_remediation(runtime: Runtime, incident_status: str = "investigated"):
    signal = DetectionSignal(
        rule="service_unavailable", service="payment-service", severity="critical",
        source="docker", description="Payment service stopped.", observed_value="exited",
    )
    incident = Incident(
        fingerprint=signal.fingerprint, service=signal.service, title=signal.description,
        severity="critical", status=incident_status, signal=signal,
        investigation_id=PLACEHOLDER_INVESTIGATION_ID,
        investigation_report="Investigation completed.",
    )
    request = RemediationRequest(
        incident_id=incident.incident_id, investigation_id=incident.investigation_id,
        service=incident.service, action="start_service", reason="Service is stopped.",
        severity="critical",
    )
    incident.remediation_id = request.remediation_id
    incident.remediation_action = request.action
    incident.remediation_status = request.status
    runtime.monitor.incident_history.append(incident)
    runtime.monitor.active_incidents[incident.fingerprint] = incident
    runtime.monitor.remediation_manager.requests[request.remediation_id] = request
    return incident, request


def test_api_and_restart_isolation():
    before = report_snapshot(REAL_REPORTS)
    with TemporaryDirectory(prefix="netsentinel-api-smoke-") as temp:
        report_root = Path(temp) / "reports-fixture"
        test_app = create_app(report_root)
        fake_result = {
            "status": "completed",
            "started_at": utc_now().isoformat(),
            "completed_at": utc_now().isoformat(),
            "evidence": [{"evidence_id": "E001", "success": True}],
            "final_report": "Mocked API smoke investigation.",
            "model_rounds": 1,
            "tool_calls": 1,
        }
        empty_scan = {"signals": [], "checked": [], "errors": []}
        with (
            patch.dict("os.environ", {"NETSENTINEL_REMEDIATION_ENABLED": "false"}),
            patch("app.detection.detector.IncidentDetector.scan", new=AsyncMock(return_value=empty_scan)),
            patch("app.tools.infrastructure.InfrastructureTools.get_infrastructure_summary", new=AsyncMock(return_value={"source": "mock", "total_containers": 14, "containers": []})),
            patch("app.tools.metrics.MetricsTools.get_metric", new=AsyncMock(return_value={"source": "mock", "metric": "cpu_usage", "data": {"result": []}})),
            patch("app.workflows.investigation.investigate", new=AsyncMock(return_value=fake_result)),
        ):
            with TestClient(test_app) as client:
                rt = client.app.state.runtime
                assert rt.report_root == report_root.resolve()
                assert rt.monitor.report_directory.resolve() == report_root.resolve()
                assert rt.monitor.remediation_manager.audit.directory.resolve() == (report_root / "remediation").resolve()
                assert report_root.exists()
                assert REAL_REPORTS.resolve() != report_root.resolve()

                assert client.get("/internal/health").status_code == 200
                infra = client.get("/internal/infrastructure")
                assert infra.status_code == 200
                assert infra.json()["total_containers"] == 14
                metric = client.get("/internal/metrics", params={"service": "all", "metric": "cpu_usage"})
                assert metric.status_code == 200

                status = client.get("/internal/monitor/status").json()
                assert status["running"] is False
                assert status["remediation_enabled"] is False
                assert client.post("/internal/investigations", json={"query": "   "}).status_code == 422

                pending_signal = DetectionSignal(
                    rule="high_cpu_usage", service="payment-service", severity="medium",
                    source="prometheus", description="CPU elevated.", observed_value=90.0,
                    threshold=80.0,
                )
                rt.monitor.detector.scan = AsyncMock(return_value={
                    "signals": [pending_signal],
                    "checked": [pending_signal.fingerprint],
                    "errors": [],
                })
                asyncio.run(rt.monitor.scan_once())
                distinct_status = client.get("/internal/monitor/status").json()
                assert distinct_status["anomalies"] == 1
                assert distinct_status["active_incidents"] == 0
                rt.monitor.detector.scan = AsyncMock(return_value=empty_scan)

                started = client.post("/internal/monitor/start", json={"remediation_enabled": False})
                assert started.status_code == 200
                assert started.json()["running"] is True
                assert client.post("/internal/monitor/stop").json()["running"] is False

                created = client.post("/internal/investigations", json={"query": "Check mocked system state"})
                assert created.status_code == 202
                investigation_id = created.json()["investigation_id"]
                persisted = client.get(f"/internal/investigations/{investigation_id}").json()
                assert persisted["report"] == fake_result["final_report"]
                assert persisted["created_at"]
                listed_ids = {item["investigation_id"] for item in client.get("/internal/investigations").json()["investigations"]}
                assert investigation_id in listed_ids

                incident, approved = add_remediation(rt)
                manager = rt.monitor.remediation_manager
                rt.monitor.remediation_enabled = True

                async def finish(request):
                    await asyncio.sleep(0.05)
                    request.status = "succeeded"

                manager.execute_approved = finish
                approval = client.post(
                    f"/internal/remediations/{approved.remediation_id}/approve",
                    json={"operator": "api-smoke"},
                )
                assert approval.status_code == 202, approval.text
                assert approval.json()["status"] in {"executing", "approved", "succeeded"}
                time.sleep(0.1)
                assert approved.status == "succeeded"
                assert incident.remediation_status == "succeeded"
                duplicate = client.post(
                    f"/internal/remediations/{approved.remediation_id}/approve",
                    json={"operator": "api-smoke"},
                )
                assert duplicate.status_code == 409

                _, rejected = add_remediation(rt)
                rejected_response = client.post(
                    f"/internal/remediations/{rejected.remediation_id}/reject",
                    json={"operator": "api-smoke", "reason": "Manual review"},
                )
                assert rejected_response.status_code == 200
                assert rejected.status == "rejected"

                _, resolved = add_remediation(rt, "resolved")
                stale_response = client.post(
                    f"/internal/remediations/{resolved.remediation_id}/approve",
                    json={"operator": "api-smoke"},
                )
                assert stale_response.status_code == 409

                interrupted_incident, interrupted = add_remediation(rt)
                interrupted.status = "verifying"
                interrupted_incident.remediation_status = "verifying"
                rt.save_incident(interrupted_incident)
                rt.save_remediation(interrupted)

                stale_incident, stale_pending = add_remediation(rt)
                stale_pending.created_at = utc_now() - timedelta(minutes=11)
                stale_incident.remediation_id = stale_pending.remediation_id
                rt.save_incident(stale_incident)
                rt.save_remediation(stale_pending)

                queued_id = str(uuid4())
                rt.save_job({
                    "investigation_id": queued_id,
                    "status": "queued",
                    "query": "Queued restart fixture",
                    "evidence": [],
                    "report": None,
                    "created_at": utc_now().isoformat(),
                })

                duplicate_incidents = []
                for _ in range(2):
                    duplicate_incident, _ = add_remediation(rt)
                    duplicate_incidents.append(duplicate_incident)
                    rt.save_incident(duplicate_incident)

            with TestClient(create_app(report_root)) as restarted:
                recovered = restarted.get(f"/internal/investigations/{investigation_id}").json()
                assert recovered["report"] == fake_result["final_report"]
                assert recovered["created_at"]

                interrupted_after = restarted.get(f"/internal/remediations/{interrupted.remediation_id}").json()
                assert interrupted_after["status"] == "failed"
                linked = restarted.get(f"/internal/incidents/{interrupted_incident.incident_id}").json()["incident"]
                assert linked["remediation_status"] == "failed"

                stale_after = restarted.get(f"/internal/remediations/{stale_pending.remediation_id}").json()
                assert stale_after["status"] == "expired"
                queued_after = restarted.get(f"/internal/investigations/{queued_id}").json()
                assert queued_after["status"] == "failed"
                assert "interrupted" in queued_after["error"].lower()

                status_after = restarted.get("/internal/monitor/status").json()
                duplicate_warning = next(
                    warning for warning in status_after["recovery_warnings"]
                    if warning["code"] == "duplicate_active_fingerprint"
                )
                incidents_after = restarted.get("/internal/incidents").json()["incidents"]
                matching_incidents = [item for item in incidents_after if item["fingerprint"] == "service_unavailable:payment-service"]
                assert len(matching_incidents) >= 2
                canonical = min(matching_incidents, key=lambda item: (item["detected_at"], item["incident_id"]))
                assert duplicate_warning["selected_incident_id"] == canonical["incident_id"]
                listed_after = restarted.get("/internal/investigations").json()["investigations"]
                assert PLACEHOLDER_INVESTIGATION_ID not in {item["investigation_id"] for item in listed_after}
                audit_events = (report_root / "remediation" / "audit-events.jsonl").read_text(encoding="utf-8").splitlines()
                audit_names = {json.loads(line)["event"] for line in audit_events if line.strip()}
                assert "restart_interrupted_remediation" in audit_names
                assert "restart_expired_pending_approval" in audit_names

        after = report_snapshot(REAL_REPORTS)
        assert before == after, "API smoke test changed genuine or existing report files."


if __name__ == "__main__":
    test_api_and_restart_isolation()
    print("API isolation and restart smoke tests passed!")
