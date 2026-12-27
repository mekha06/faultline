
import asyncio
import json

from app.tools.infrastructure import InfrastructureTools


async def main():

    tools = InfrastructureTools()

    print("\n--- List Containers ---")

    containers = await tools.list_containers()

    print(json.dumps(containers, indent=2))

    assert containers["count"] > 0

    assert any(
        container["service"] == "payment-service"
        for container in containers["containers"]
    )

    print("\n--- Inspect Payment Service ---")

    inspection = await tools.inspect_container(
        "payment-service"
    )

    print(json.dumps(inspection, indent=2))

    assert inspection["service"] == "payment-service"
    assert isinstance(inspection["running"], bool)
    assert isinstance(inspection["restart_count"], int)

    print("\n--- Payment Service Health ---")

    health = await tools.get_container_health(
        "payment-service"
    )

    print(json.dumps(health, indent=2))

    print("\n--- Container Restart Counts ---")

    restarts = await tools.get_restart_counts()

    print(json.dumps(restarts, indent=2))

    assert not restarts["inspection_errors"]

    print("\n--- Unhealthy Containers ---")

    unhealthy = await tools.get_unhealthy_containers()

    print(json.dumps(unhealthy, indent=2))

    assert not unhealthy["inspection_errors"]

    print("\n--- Infrastructure Summary ---")

    summary = await tools.get_infrastructure_summary()

    print(json.dumps(summary, indent=2))

    assert summary["total_containers"] > 0
    assert summary["inspection_failures"] == 0

    assert (
        summary["running"]
        + summary["not_running"]
        + summary["inspection_failures"]
        == summary["total_containers"]
    )

    print("\n--- Invalid Service Validation ---")

    try:
        await tools.inspect_container(
            "invalid-service"
        )

    except ValueError as exc:
        print(f"Validation passed: {exc}")

    else:
        raise AssertionError(
            "Invalid service was accepted"
        )

    print("\n--- Command Injection Validation ---")

    try:
        await tools.inspect_container(
            "payment-service; docker stop postgres"
        )

    except ValueError as exc:
        print(f"Validation passed: {exc}")

    else:
        raise AssertionError(
            "Unsafe service input was accepted"
        )

    print("\nAll infrastructure inspection tests passed!")


if __name__ == "__main__":
    asyncio.run(main())
