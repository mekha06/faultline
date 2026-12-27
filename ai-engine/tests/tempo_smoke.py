
import asyncio
import json

from app.tools.tempo import TempoClient


async def main():
    client = TempoClient()

    print("\n--- Available Trace Tags ---")

    tags = await client.get_tags()

    print(json.dumps(tags, indent=2))

    print("\n--- Search Payment Service Traces ---")

    result = await client.search(
        query=(
            '{ resource.service.name = "payment-service" '
            '&& span.http.request.method = "POST" }'
        ),
        minutes=15,
        limit=5,
    )

    traces = result.get("traces", [])

    print(json.dumps(traces, indent=2))

    print(f"\nTotal traces found: {len(traces)}")

    if not traces:
        raise RuntimeError(
            "No recent payment transaction traces found. "
            "Generate traffic and retry."
        )

    trace_id = traces[0]["traceID"]
    normalized_id = trace_id.lower().zfill(32)

    print("\n--- Retrieve Distributed Trace ---")

    print(f"Original Trace ID: {trace_id}")
    print(f"Normalized Trace ID: {normalized_id}")

    trace = await client.get_trace(trace_id)

    print(f"Response keys: {list(trace.keys())}")

    batches = trace.get(
        "batches",
        trace.get("resourceSpans", [])
    )

    total_spans = 0
    services = set()

    for batch in batches:

        attributes = batch.get(
            "resource", {}
        ).get("attributes", [])

        for attribute in attributes:
            if attribute.get("key") == "service.name":

                service = attribute.get(
                    "value", {}
                ).get("stringValue")

                if service:
                    services.add(service)

        scopes = batch.get(
            "scopeSpans",
            batch.get("instrumentationLibrarySpans", [])
        )

        for scope in scopes:
            total_spans += len(
                scope.get("spans", [])
            )

    print(f"Total spans: {total_spans}")
    print(f"Services involved: {sorted(services)}")

    if total_spans == 0:
        raise RuntimeError(
            "Trace retrieved but no spans were parsed"
        )

    print("\n--- Cross-Service Verification ---")

    if len(services) < 2:
        raise RuntimeError(
            "Expected a distributed transaction involving "
            "multiple services"
        )

    print(
        f"Cross-service trace verified: "
        f"{len(services)} services"
    )

    print("\n--- Input Validation ---")

    try:
        await client.get_trace("invalid")

    except ValueError as exc:
        print(f"Validation passed: {exc}")

    else:
        raise AssertionError(
            "Invalid trace ID was accepted"
        )

    print("\n--- All-Zero Trace ID Validation ---")

    try:
        await client.get_trace("0" * 32)

    except ValueError as exc:
        print(f"Validation passed: {exc}")

    else:
        raise AssertionError(
            "All-zero trace ID was accepted"
        )

    print("\nTempo smoke test passed!")


if __name__ == "__main__":
    asyncio.run(main())
