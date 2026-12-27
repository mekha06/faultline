
from pydantic import ValidationError

from app.schemas.remediation import RemediationRequest
from app.remediation.policy import RemediationPolicy


def main():

    policy = RemediationPolicy()

    def make_request(service, action):
        return RemediationRequest(
            incident_id="test-incident-001",
            service=service,
            action=action,
            reason="Controlled remediation policy test",
            severity="critical",
        )

    print("\n=== TEST 1: Start Payment Service ===")

    request = make_request(
        "payment-service",
        "start_service",
    )

    decision = policy.evaluate(request)

    assert decision.allowed
    assert decision.requires_approval
    assert request.status == "pending_approval"

    assert decision.command == [
        "docker", "compose", "-p", "netsentinel",
        "start", "payment-service",
    ]

    print(decision.model_dump_json(indent=2))

    print("\n=== TEST 2: Restart Product Service ===")

    decision = policy.evaluate(
        make_request(
            "product-service",
            "restart_service",
        )
    )

    assert decision.allowed
    assert decision.requires_approval

    print("PASS: Restart permitted with approval")

    print("\n=== TEST 3: Block PostgreSQL Restart ===")

    decision = policy.evaluate(
        make_request(
            "postgres",
            "restart_service",
        )
    )

    assert not decision.allowed
    assert decision.command is None

    print("PASS: Protected service blocked")

    print("\n=== TEST 4: Block Command Injection ===")

    decision = policy.evaluate(
        make_request(
            "payment-service; docker compose down",
            "restart_service",
        )
    )

    assert not decision.allowed

    print("PASS: Invalid service blocked")

    print("\n=== TEST 5: Clear Injected Fault ===")

    decision = policy.evaluate(
        make_request(
            "payment-service",
            "clear_injected_fault",
        )
    )

    assert decision.allowed
    assert decision.requires_approval
    assert decision.command[-1] == (
        "/tmp/netsentinel-fault.json"
    )

    print("PASS: Fault removal permitted with approval")

    print("\n=== TEST 6: Invalid Fault Target ===")

    decision = policy.evaluate(
        make_request(
            "product-service",
            "clear_injected_fault",
        )
    )

    assert not decision.allowed

    print("PASS: Unsupported fault target blocked")

    print("\n=== TEST 7: Unsupported Action ===")

    try:
        make_request(
            "payment-service",
            "delete_container",
        )
    except ValidationError:
        print("PASS: Unsupported action rejected")
    else:
        raise AssertionError(
            "Unsupported action was accepted"
        )

    print("\nAll remediation policy tests passed!")


if __name__ == "__main__":
    main()
