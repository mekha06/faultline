
import asyncio

from unittest.mock import AsyncMock, patch

from app.schemas.remediation import RemediationRequest
from app.remediation.verification import RecoveryVerifier


def make_request(action="start_service"):

    return RemediationRequest(
        incident_id="verification-test-001",
        service="payment-service",
        action=action,
        reason="Controlled recovery verification test",
        severity="critical",
        status="verifying",
        execution_result={
            "success": True,
            "return_code": 0,
        },
    )


def healthy_container():

    return {
        "service": "payment-service",
        "status": "running",
        "running": True,
        "paused": False,
        "restarting": False,
        "health": {
            "status": "healthy",
        },
    }


async def main():

    verifier = RecoveryVerifier()

    verifier.infrastructure.inspect_container = AsyncMock(
        return_value=healthy_container()
    )

    verifier._check_application = AsyncMock(
        return_value={
            "success": True,
            "stdout": "/health: 200\n/ready: 200",
        }
    )

    verifier._check_fault_removed = AsyncMock(
        return_value={
            "success": True,
            "stdout": "Fault file absent",
        }
    )

    with (
        patch(
            "app.remediation.verification."
            "MAX_VERIFICATION_ATTEMPTS",
            3,
        ),
        patch(
            "app.remediation.verification.asyncio.sleep",
            new_callable=AsyncMock,
        ),
    ):

        print("\n=== TEST 1: Successful Recovery ===")

        request = make_request()

        result = await verifier.verify(request)

        assert result["success"]
        assert request.status == "succeeded"
        assert request.completed_at is not None
        assert result["attempt_count"] == 1

        print("PASS: Healthy service recovery verified")

        print("\n=== TEST 2: Block Unexecuted Request ===")

        request = make_request()
        request.status = "pending_approval"

        result = await verifier.verify(request)

        assert not result["success"]

        print("PASS: Invalid verification state blocked")

        print("\n=== TEST 3: Delayed Recovery ===")

        verifier.infrastructure.inspect_container.side_effect = [
            {
                "status": "running",
                "running": True,
                "health": {
                    "status": "starting",
                },
            },
            healthy_container(),
        ]

        request = make_request()

        result = await verifier.verify(request)

        assert result["success"]
        assert result["attempt_count"] == 2

        print("PASS: Recovery verified after retry")

        verifier.infrastructure.inspect_container.side_effect = None

        print("\n=== TEST 4: Container Remains Unhealthy ===")

        verifier.infrastructure.inspect_container.return_value = {
            "status": "running",
            "running": True,
            "health": {
                "status": "unhealthy",
            },
        }

        request = make_request()

        result = await verifier.verify(request)

        assert not result["success"]
        assert request.status == "verification_failed"
        assert result["attempt_count"] == 3

        print("PASS: Unhealthy recovery rejected")

        print("\n=== TEST 5: Application Readiness Failure ===")

        verifier.infrastructure.inspect_container.return_value = (
            healthy_container()
        )

        verifier._check_application.return_value = {
            "success": False,
            "stdout": "/health: 200\n/ready: 500",
        }

        request = make_request()

        result = await verifier.verify(request)

        assert not result["success"]
        assert request.status == "verification_failed"

        print("PASS: Running but unready service rejected")

        print("\n=== TEST 6: Successful Fault Removal ===")

        verifier._check_application.return_value = {
            "success": True,
            "stdout": "/health: 200\n/ready: 200",
        }

        request = make_request(
            action="clear_injected_fault"
        )

        result = await verifier.verify(request)

        assert result["success"]
        assert result["attempts"][-1]["fault_removed"]

        print("PASS: Fault removal verified")

        print("\n=== TEST 7: Fault Still Present ===")

        verifier._check_fault_removed.return_value = {
            "success": False,
            "stdout": "Fault file exists",
        }

        request = make_request(
            action="clear_injected_fault"
        )

        result = await verifier.verify(request)

        assert not result["success"]
        assert request.status == "verification_failed"

        print("PASS: Persistent fault detected")

        print("\n=== TEST 8: Infrastructure Inspection Failure ===")

        verifier.infrastructure.inspect_container.side_effect = (
            RuntimeError("Simulated inspection failure")
        )

        request = make_request()

        result = await verifier.verify(request)

        assert not result["success"]
        assert request.status == "verification_failed"
        assert "error" in result["attempts"][0]

        print("PASS: Inspection failure handled safely")

    print("\nAll recovery verification tests passed!")


if __name__ == "__main__":
    asyncio.run(main())
