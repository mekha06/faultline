
import asyncio

from unittest.mock import AsyncMock, Mock, patch

from app.schemas.remediation import RemediationRequest

from app.remediation.approval import (
    ApprovalManager,
    calculate_approval_fingerprint,
)

from app.remediation.executor import RemediationExecutor


def make_request(service="payment-service"):

    return RemediationRequest(
        incident_id="approval-test-001",
        service=service,
        action="start_service",
        reason="Service unavailable",
        severity="critical",
    )


async def main():

    manager = ApprovalManager()

    print("\n=== TEST 1: Approve Request ===")

    request = make_request()

    manager.approve(request, "test-operator")

    assert request.status == "approved"
    assert request.approved_by == "test-operator"
    assert request.approved_at is not None
    assert request.approval_fingerprint is not None

    print("PASS: Approval recorded")

    print("\n=== TEST 2: Reject Request ===")

    request = make_request()

    manager.reject(
        request,
        "test-operator",
        "Manual investigation required",
    )

    assert request.status == "rejected"
    assert request.rejected_at is not None
    assert request.rejection_reason is not None

    print("PASS: Rejection recorded")

    print("\n=== TEST 3: Block Rejected Request Approval ===")

    try:
        manager.approve(request, "test-operator")

    except ValueError:
        print("PASS: Rejected request cannot be approved")

    else:
        raise AssertionError(
            "Rejected request was approved"
        )

    print("\n=== TEST 4: Block Protected Service ===")

    request = make_request("postgres")

    try:
        manager.approve(request, "test-operator")

    except ValueError:
        print("PASS: Protected service approval blocked")

    else:
        raise AssertionError(
            "Protected service was approved"
        )

    print("\n=== TEST 5: Detect Request Modification ===")

    request = make_request()

    manager.approve(request, "test-operator")

    original = request.approval_fingerprint

    request.service = "order-service"

    modified = calculate_approval_fingerprint(request)

    assert original != modified

    executor = RemediationExecutor()

    executor.infrastructure.inspect_container = AsyncMock(
        return_value={
            "status": "exited",
            "running": False,
        }
    )

    executor._run_command = Mock()

    result = await executor.execute(request)

    assert not result["success"]
    executor._run_command.assert_not_called()

    print("PASS: Modified approved request blocked")

    print("\n=== TEST 6: Terminal Approval ===")

    request = make_request()

    with patch(
        "builtins.input",
        side_effect=["test-operator", "APPROVE"],
    ):
        manager.request_terminal_approval(request)

    assert request.status == "approved"

    print("PASS: Terminal approval successful")

    print("\n=== TEST 7: Terminal Rejection ===")

    request = make_request()

    with patch(
        "builtins.input",
        side_effect=[
            "test-operator",
            "REJECT",
            "Not safe at this time",
        ],
    ):
        manager.request_terminal_approval(request)

    assert request.status == "rejected"

    result = await executor.execute(request)

    assert not result["success"]
    executor._run_command.assert_not_called()

    print("PASS: Rejected action cannot execute")

    print("\n=== TEST 8: Interrupted Approval ===")

    request = make_request()

    with patch(
        "builtins.input",
        side_effect=KeyboardInterrupt,
    ):
        manager.request_terminal_approval(request)

    assert request.status == "rejected"

    print("PASS: Interrupted approval safely rejected")

    print("\nAll remediation approval tests passed!")


if __name__ == "__main__":
    asyncio.run(main())
