import asyncio
import json

from app.tools.metrics import MetricsTools


async def main():
    tools = MetricsTools()

    checks = [
        ("Request rate", tools.get_request_rate),
        ("Average latency", tools.get_average_latency),
        ("HTTP error rate", tools.get_http_error_rate),
        ("CPU usage", tools.get_cpu_usage),
        ("Memory usage", tools.get_memory_usage),
        (
            "Telemetry availability",
            tools.get_telemetry_availability,
        ),
    ]

    for name, function in checks:
        print(f"\n{'=' * 50}")
        print(name)
        print("=" * 50)

        result = await function()

        print(json.dumps(result, indent=2))

    print("\nTesting service-specific CPU query...")

    cpu = await tools.get_cpu_usage(
        service="product-service"
    )

    print(json.dumps(cpu, indent=2))

    print("\nTesting historical CPU query...")

    history = await tools.get_metric_history(
        metric="cpu_usage",
        service="product-service",
        minutes=5,
        step=30,
    )

    for series in history["data"]["result"]:
        print("Labels:", series["metric"])
        print("Number of samples:", len(series["values"]))

    print("\nTesting invalid service protection...")

    try:
        await tools.get_cpu_usage("invalid-service")
    except ValueError as exc:
        print("Validation successful:", exc)
    else:
        raise AssertionError("Invalid service was accepted")

    print("\nAll metric query calls completed successfully!")


if __name__ == "__main__":
    asyncio.run(main())