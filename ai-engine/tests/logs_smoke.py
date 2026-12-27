
import asyncio
import json

from app.tools.logs import LogsTools


async def main():
    tools = LogsTools()

    print("\n--- Recent Payment Logs ---")

    recent = await tools.get_recent_logs(
        service="payment-service",
        minutes=15,
        limit=5,
    )

    print(json.dumps(recent, indent=2))

    if recent["count"] == 0:
        raise RuntimeError(
            "No recent payment logs. Generate traffic."
        )

    print("\n--- Error Logs ---")

    errors = await tools.get_error_logs(
        service="all",
        minutes=15,
        limit=5,
    )

    print(json.dumps(errors, indent=2))

    print("\n--- Warning Logs ---")

    warnings = await tools.get_warning_logs(
        service="all",
        minutes=15,
        limit=5,
    )

    print(json.dumps(warnings, indent=2))

    print("\n--- Keyword Search ---")

    search = await tools.search_logs(
        keyword="HTTP request completed",
        service="payment-service",
        minutes=15,
        limit=5,
    )

    print(json.dumps(search, indent=2))

    assert search["count"] > 0

    print("\n--- Trace ID Correlation ---")

    trace_id = next(
        (
            log["traceId"]
            for log in recent["logs"]
            if log.get("traceId")
        ),
        None,
    )

    if not trace_id:
        raise RuntimeError("No trace ID found")

    trace_logs = await tools.get_logs_by_trace_id(
        trace_id=trace_id,
        minutes=15,
    )

    print(json.dumps(trace_logs, indent=2))

    assert trace_logs["count"] > 0

    print("\n--- Input Validation ---")

    try:
        await tools.get_recent_logs(
            service="invalid-service"
        )
    except ValueError as exc:
        print(f"Validation passed: {exc}")
    else:
        raise AssertionError(
            "Invalid service was accepted"
        )

    try:
        await tools.get_logs_by_trace_id("invalid")
    except ValueError as exc:
        print(f"Validation passed: {exc}")
    else:
        raise AssertionError(
            "Invalid trace ID was accepted"
        )

    print("\nAll log investigation tests passed!")


if __name__ == "__main__":
    asyncio.run(main())
