
import asyncio
import json

from app.tools.infrastructure import InfrastructureTools


async def main():

    tools = InfrastructureTools()

    print("\n--- Inspect Payment Service ---")

    payment = await tools.inspect_container(
        "payment-service"
    )

    print(json.dumps(payment, indent=2))

    assert payment["running"] is False, (
        "Payment Service is expected to be stopped"
    )

    print("\n--- Detect Unhealthy Containers ---")

    unhealthy = await tools.get_unhealthy_containers()

    print(json.dumps(unhealthy, indent=2))

    assert any(
        container["service"] == "payment-service"
        for container in unhealthy["containers"]
    ), "Stopped Payment Service was not detected"

    print("\n--- Infrastructure Summary ---")

    summary = await tools.get_infrastructure_summary()

    print(json.dumps(summary, indent=2))

    assert summary["not_running"] >= 1

    assert summary["overall_status"] == "needs_review"

    print("\nInfrastructure failure detection test passed!")


if __name__ == "__main__":
    asyncio.run(main())
