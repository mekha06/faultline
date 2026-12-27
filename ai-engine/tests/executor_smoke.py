
import asyncio

from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, Mock

from app.schemas.remediation import RemediationRequest
from app.remediation.executor import RemediationExecutor
from app.remediation.approval import (
    calculate_approval_fingerprint,
)

def make_request(
    service="payment-service",
    action="start_service",
):

    return RemediationRequest(
        incident_id="executor-test-001",
        service=service,
        action=action,
        reason="Controlled executor test",
        severity="critical",
    )


def approve_for_test(request):

    request.status = "approved"
    request.approved_by = "test-operator"
    request.approved_at = datetime.now(timezone.utc)

    request.approval_fingerprint = (
        calculate_approval_fingerprint(request)
    )

    return request


async def main():

    executor = RemediationExecutor()

    # Replace real infrastructure inspection with mock data.
    executor.infrastructure.inspect_container = AsyncMock(
        return_value={
            "service": "payment-service",
            "status": "exited",
            "running": False,
        }
    )

    # Replace actual command execution with a mock.
    # No Docker commands will run.
    executor._run_command = Mock(
        return_value={
            "success": True,
            "return_code": 0,
            "stdout": "Container started",
            "stderr": "",
            "duration_seconds": 0.5,
        }
    )

    print("\n=== TEST 1: Block Unapproved Request ===")

    request = make_request()
    result = await executor.execute(request)

    assert not result["success"]
    executor._run_command.assert_not_called()

    print("PASS: Unapproved execution blocked")

    print("\n=== TEST 2: Block Missing Approval Details ===")

    request = make_request()
    request.status = "approved"

    result = await executor.execute(request)

    assert not result["success"]
    executor._run_command.assert_not_called()

    print("PASS: Missing approval details blocked")

    print("\n=== TEST 3: Block Expired Approval ===")

    request = make_request()

    request.created_at = (
        datetime.now(timezone.utc)
        - timedelta(minutes=20)
    )

    approve_for_test(request)

    request.approved_at = (
        datetime.now(timezone.utc)
        - timedelta(minutes=15)
    )

    result = await executor.execute(request)

    assert not result["success"]
    assert request.status == "expired"
    executor._run_command.assert_not_called()

    print("PASS: Expired approval blocked")

    print("\n=== TEST 4: Block Protected Service ===")

    request = approve_for_test(
        make_request(service="postgres")
    )

    result = await executor.execute(request)

    assert not result["success"]
    executor._run_command.assert_not_called()

    print("PASS: Protected service blocked")

    print("\n=== TEST 5: Block Invalid Container State ===")

    executor.infrastructure.inspect_container.return_value = {
        "service": "payment-service",
        "status": "running",
        "running": True,
    }

    request = approve_for_test(make_request())

    result = await executor.execute(request)

    assert not result["success"]
    executor._run_command.assert_not_called()

    print("PASS: Starting a running container blocked")

    print("\n=== TEST 6: Execute Approved Request ===")

    executor.infrastructure.inspect_container.return_value = {
        "service": "payment-service",
        "status": "exited",
        "running": False,
    }

    request = approve_for_test(make_request())

    result = await executor.execute(request)

    assert result["success"]
    assert request.status == "verifying"
    assert request.execution_result is not None

    executor._run_command.assert_called_once_with([
        "docker",
        "compose",
        "-p",
        "netsentinel",
        "start",
        "payment-service",
    ])

    print("PASS: Approved command executed using mock")

    print("\n=== TEST 7: Block Duplicate Execution ===")

    request.status = "approved"

    result = await executor.execute(request)

    assert not result["success"]
    assert executor._run_command.call_count == 1

    print("PASS: Duplicate execution blocked")

    print("\n=== TEST 8: Handle Execution Failure ===")

    executor._run_command.return_value = {
        "success": False,
        "return_code": 1,
        "message": "Simulated Docker failure",
    }

    request = approve_for_test(make_request())

    result = await executor.execute(request)

    assert not result["success"]
    assert request.status == "failed"
    assert request.error is not None

    print("PASS: Execution failure recorded")

    print("\nAll remediation executor tests passed!")


if __name__ == "__main__":
    asyncio.run(main())
