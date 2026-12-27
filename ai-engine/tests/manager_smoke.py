
import asyncio
import json

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

from app.schemas.incident import Incident, DetectionSignal
from app.remediation.manager import RemediationManager


def make_incident(
    service="payment-service",
    rule="service_unavailable",
    observed_value="exited",
):

    signal = DetectionSignal(
        rule=rule,
        service=service,
        severity="critical",
        source="docker",
        description=f"{service} requires attention.",
        observed_value=observed_value,
        threshold="running",
    )

    return Incident(
        fingerprint=signal.fingerprint,
        service=service,
        title=signal.description,
        severity="critical",
        status="investigated",
        signal=signal,
        investigation_id="test-investigation-001",
        investigation_status="completed",
        investigation_report=(
            "Investigation completed. "
            "Operator review recommended."
        ),
    )


async def mock_execution(request):

    result = {
        "success": True,
        "return_code": 0,
        "stdout": "Container started",
    }

    request.execution_result = result
    request.status = "verifying"

    return result


async def mock_verification(request):

    return {
        "success": True,
        "message": "Target recovery verified.",
        "business_flow_verified": False,
    }


async def main():

    with TemporaryDirectory() as directory:

        manager = RemediationManager(
            audit_directory=directory
        )

        manager.executor.execute = AsyncMock(
            side_effect=mock_execution
        )

        manager.verifier.verify = AsyncMock(
            side_effect=mock_verification
        )

        print("\n=== TEST 1: Generate Proposal ===")

        incident = make_incident()

        request = manager.propose(incident)

        assert request is not None
        assert request.action == "start_service"
        assert request.service == "payment-service"
        assert request.status == "pending_approval"

        print("PASS: Correct remediation proposed")

        print("\n=== TEST 2: Block Duplicate Proposal ===")

        duplicate = manager.propose(incident)

        assert duplicate is None

        print("PASS: Duplicate proposal blocked")

        print("\n=== TEST 3: Block Protected Service ===")

        incident = make_incident(
            service="postgres"
        )

        request = manager.propose(incident)

        assert request is None

        print("PASS: PostgreSQL remediation blocked")

        print("\n=== TEST 4: Unsupported Incident ===")

        incident = make_incident(
            rule="high_cpu_usage",
            observed_value=95.0,
        )

        request = manager.propose(incident)

        assert request is None

        print("PASS: CPU anomaly requires manual review")

        print("\n=== TEST 5: Unhealthy Container Requires Manual Review ===")

        incident = make_incident(
            rule="unhealthy_container",
            observed_value="unhealthy",
        )

        request = manager.propose(incident)

        assert request is None

        print("PASS: Restart proposal remains manual")

        print("\n=== TEST 6: Block Missing Container ===")

        incident = make_incident(
            observed_value="missing"
        )

        request = manager.propose(incident)

        assert request is None

        print("PASS: Missing container requires manual review")

        print("\n=== TEST 7: Approved Pipeline ===")

        incident = make_incident()

        with patch(
            "builtins.input",
            side_effect=[
                "test-operator",
                "APPROVE",
            ],
        ):

            request = await manager.handle_incident(
                incident
            )

        assert request is not None
        assert request.status == "succeeded"
        assert request.approved_by == "test-operator"
        assert request.execution_result["success"]
        assert request.verification_result["success"]

        manager.executor.execute.assert_awaited_once()
        manager.verifier.verify.assert_awaited_once()

        successful_request = request

        print("PASS: Complete approved pipeline succeeded")

        print("\n=== TEST 8: Rejected Pipeline ===")

        incident = make_incident()

        with patch(
            "builtins.input",
            side_effect=[
                "test-operator",
                "REJECT",
                "Manual review required",
            ],
        ):

            request = await manager.handle_incident(
                incident
            )

        assert request is not None
        assert request.status == "rejected"

        assert (
            manager.executor.execute.await_count == 1
        )

        print("PASS: Rejected pipeline did not execute")

        print("\n=== TEST 9: Execution Failure ===")

        manager.executor.execute.side_effect = None

        manager.executor.execute.return_value = {
            "success": False,
            "message": "Simulated Docker failure",
        }

        incident = make_incident()

        with patch(
            "builtins.input",
            side_effect=[
                "test-operator",
                "APPROVE",
            ],
        ):

            request = await manager.handle_incident(
                incident
            )

        assert request.status == "failed"

        assert (
            manager.verifier.verify.await_count == 1
        )

        print("PASS: Failed execution recorded safely")

        print("\n=== TEST 10: Verification Failure ===")

        manager.executor.execute.side_effect = (
            mock_execution
        )

        manager.verifier.verify.side_effect = None

        manager.verifier.verify.return_value = {
            "success": False,
            "message": "Service remains unhealthy",
        }

        incident = make_incident()

        with patch(
            "builtins.input",
            side_effect=[
                "test-operator",
                "APPROVE",
            ],
        ):

            request = await manager.handle_incident(
                incident
            )

        assert request.status == "verification_failed"

        print("PASS: Unsuccessful recovery recorded")

        print("\n=== TEST 11: Audit Persistence ===")

        report_path = (
            Path(directory)
            / f"{successful_request.remediation_id}.json"
        )

        assert report_path.exists()

        report = json.loads(
            report_path.read_text(encoding="utf-8")
        )

        assert report["status"] == "succeeded"
        assert report["approved_by"] == "test-operator"

        event_path = (
            Path(directory) / "audit-events.jsonl"
        )

        assert event_path.exists()

        events = [
            json.loads(line)
            for line in event_path.read_text(
                encoding="utf-8"
            ).splitlines()
            if line.strip()
        ]

        event_names = {
            event["event"]
            for event in events
        }

        assert "remediation_proposed" in event_names
        assert "remediation_approved" in event_names
        assert "remediation_rejected" in event_names
        assert "execution_completed" in event_names
        assert "remediation_succeeded" in event_names
        assert "execution_failed" in event_names

        assert (
            "remediation_verification_failed"
            in event_names
        )

        print("PASS: Remediation audit records persisted")

    print("\nAll remediation manager tests passed!")


if __name__ == "__main__":
    asyncio.run(main())
