
import asyncio
from tempfile import TemporaryDirectory

from unittest.mock import AsyncMock, Mock, patch

from app.detection.monitor import IncidentMonitor

from tests.manager_smoke import make_incident


async def main():

    print("\n=== TEST 1: Read-Only Mode ===")

    with TemporaryDirectory(prefix="netsentinel-monitor-test-") as report_directory:
        with patch.dict(
            "os.environ",
            {"NETSENTINEL_REMEDIATION_ENABLED": "false"},
        ):
            monitor = IncidentMonitor(report_directory=report_directory)

    assert not monitor.remediation_enabled
    assert monitor.remediation_manager is None

    incident = make_incident()

    await monitor.remediate_incident(incident)

    assert incident.remediation_id is None

    print("PASS: Remediation disabled by default")

    print("\n=== TEST 2: Remediation Mode ===")

    # Mock the manager to avoid real Docker operations
    # and persistent remediation audit writes.
    report_directory = TemporaryDirectory(prefix="netsentinel-monitor-test-")
    with (
        report_directory,
        patch.dict(
            "os.environ",
            {"NETSENTINEL_REMEDIATION_ENABLED": "true"},
        ),
        patch("app.detection.monitor.RemediationManager"),
    ):
        monitor = IncidentMonitor(report_directory=report_directory.name)

    assert monitor.remediation_enabled
    assert monitor.remediation_manager is not None

    monitor.save_incident = Mock()

    manager = monitor.remediation_manager

    from app.schemas.remediation import RemediationRequest

    def make_request(incident):

        return RemediationRequest(
            incident_id=incident.incident_id,
            investigation_id=incident.investigation_id,
            service=incident.service,
            action="start_service",
            reason="Service unavailable",
            severity="critical",
        )

    manager.propose = Mock(
        side_effect=make_request
    )

    async def approve(request):

        request.status = "approved"

        return request

    async def succeed(request):

        request.status = "succeeded"

        return request

    manager.request_approval = AsyncMock(
        side_effect=approve
    )

    manager.execute_approved = AsyncMock(
        side_effect=succeed
    )

    print("PASS: Remediation mode enabled")

    print("\n=== TEST 3: Approved Incident Recovery ===")

    incident = make_incident()

    await monitor.remediate_incident(incident)

    assert incident.remediation_id is not None
    assert incident.remediation_action == "start_service"
    assert incident.remediation_status == "succeeded"

    # Recovery does not automatically resolve the incident.
    assert incident.status == "investigated"

    manager.execute_approved.assert_awaited_once()

    print("PASS: Remediation linked to incident")

    print("\n=== TEST 4: Duplicate Remediation ===")

    await monitor.remediate_incident(incident)

    assert manager.execute_approved.await_count == 1

    print("PASS: Duplicate remediation blocked")

    print("\n=== TEST 5: Rejected Remediation ===")

    async def reject(request):

        request.status = "rejected"

        return request

    manager.request_approval.side_effect = reject

    incident = make_incident()

    await monitor.remediate_incident(incident)

    assert incident.remediation_status == "rejected"
    assert manager.execute_approved.await_count == 1

    print("PASS: Rejected remediation not executed")

    print("\n=== TEST 6: Investigation Required ===")

    incident = make_incident()
    incident.status = "investigation_failed"

    await monitor.remediate_incident(incident)

    assert incident.remediation_id is None

    print("PASS: Failed investigation cannot trigger recovery")

    print("\n=== TEST 7: Unsupported Anomaly ===")

    incident = make_incident(
        rule="high_cpu_usage",
        observed_value=95.0,
    )

    await monitor.remediate_incident(incident)

    assert incident.remediation_id is None

    print("PASS: CPU anomaly remains manual")

    print("\n=== TEST 8: Pipeline Error ===")

    manager.request_approval.side_effect = RuntimeError(
        "Simulated approval failure"
    )

    incident = make_incident()

    await monitor.remediate_incident(incident)

    assert incident.remediation_status == "pipeline_error"
    assert incident.remediation_error is not None

    print("PASS: Pipeline error handled safely")

    print("\nAll monitor remediation tests passed!")


if __name__ == "__main__":
    asyncio.run(main())
