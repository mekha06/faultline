
import asyncio
import json

from app.tools.traces import TracesTools
from app.tools.logs import LogsTools


async def main():
    tools = TracesTools()
    logs_tools = LogsTools()

    print("\n--- Search Payment Traces ---")

    result = await tools.search_traces(
        service="payment-service",
        minutes=15,
        limit=5,
    )

    print(json.dumps(result, indent=2))

    print("\n--- Slow Traces ---")

    slow = await tools.get_slow_traces(
        service="all",
        threshold_ms=500,
        minutes=15,
        limit=5,
    )

    print(json.dumps(slow, indent=2))

    print("\n--- Error Traces ---")

    errors = await tools.get_error_traces(
        service="all",
        minutes=15,
        limit=5,
    )

    print(json.dumps(errors, indent=2))

    print("\n--- Retrieve Recent Payment Logs ---")

    recent = await logs_tools.get_recent_logs(
        service="payment-service",
        minutes=15,
        limit=20,
    )

    trace_id = next(
        (
            log["traceId"]
            for log in recent["logs"]
            if log.get("traceId")
            and log.get("method") == "POST"
        ),
        None,
    )

    if not trace_id:
        raise RuntimeError(
            "No payment transaction trace ID found. "
            "Generate fresh traffic."
        )

    print(f"Trace ID from Loki: {trace_id}")

    print("\n--- Retrieve Processed Trace ---")

    trace = await tools.get_trace_by_id(trace_id)

    print(f"Total spans: {trace['total_spans']}")
    print(f"Services: {trace['services']}")
    print(f"Truncated: {trace['truncated']}")

    assert trace["total_spans"] > 0
    assert "payment-service" in trace["services"]
    assert len(trace["services"]) >= 2

    print("\n--- Analyze Distributed Trace ---")

    analysis = await tools.analyze_trace(
        trace_id=trace_id,
        slow_threshold_ms=500,
    )

    print(json.dumps(analysis, indent=2))

    print("\n--- Loki-Tempo Correlation ---")

    correlated_logs = (
        await logs_tools.get_logs_by_trace_id(
            trace_id=trace_id,
            minutes=15,
        )
    )

    print(
        f"Correlated logs: "
        f"{correlated_logs['count']}"
    )

    assert correlated_logs["count"] > 0

    print("\n--- Input Validation ---")

    try:
        await tools.search_traces(
            service="invalid-service"
        )
    except ValueError as exc:
        print(f"Validation passed: {exc}")
    else:
        raise AssertionError(
            "Invalid service was accepted"
        )

    try:
        await tools.get_slow_traces(
            threshold_ms=-100
        )
    except ValueError as exc:
        print(f"Validation passed: {exc}")
    else:
        raise AssertionError(
            "Invalid threshold was accepted"
        )

    print("\nAll trace investigation tests passed!")


if __name__ == "__main__":
    asyncio.run(main())
