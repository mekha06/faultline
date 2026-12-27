
import asyncio
import json

from app.tools.registry import (
    INVESTIGATION_TOOLS,
    TOOL_MAP,
)


async def main():

    print("\n--- Registered Investigation Tools ---")

    for index, tool in enumerate(
        INVESTIGATION_TOOLS, start=1
    ):
        print(f"{index}. {tool.name}")

    print(
        f"\nTotal tools: "
        f"{len(INVESTIGATION_TOOLS)}"
    )

    assert len(INVESTIGATION_TOOLS) == 22
    assert len(TOOL_MAP) == 22

    print("\n--- Test Metrics Tool ---")

    result = await TOOL_MAP[
        "get_cpu_usage"
    ].ainvoke({
        "service": "product-service"
    })

    data = json.loads(result)

    print(json.dumps(data, indent=2))

    assert data.get("source") == "prometheus"

    print("\n--- Test Logs Tool ---")

    result = await TOOL_MAP[
        "get_recent_logs"
    ].ainvoke({
        "service": "payment-service",
        "minutes": 15,
        "limit": 5,
    })

    data = json.loads(result)

    print(json.dumps(data, indent=2))

    assert data.get("source") == "loki"

    print("\n--- Test Trace Tool ---")

    result = await TOOL_MAP[
        "search_traces"
    ].ainvoke({
        "service": "payment-service",
        "minutes": 15,
        "limit": 5,
    })

    data = json.loads(result)

    print(json.dumps(data, indent=2))

    assert data.get("source") == "tempo"

    print("\n--- Test Infrastructure Tool ---")

    result = await TOOL_MAP[
        "inspect_container"
    ].ainvoke({
        "service": "payment-service"
    })

    data = json.loads(result)

    print(json.dumps(data, indent=2))

    assert data.get("source") == "docker"
    assert data.get("service") == "payment-service"

    print("\n--- Invalid Input Handling ---")

    result = await TOOL_MAP[
        "inspect_container"
    ].ainvoke({
        "service": "invalid-service"
    })

    data = json.loads(result)

    print(json.dumps(data, indent=2))

    assert data["success"] is False
    assert data["error"] == "invalid_input"

    print("\nTool registry smoke test passed!")


if __name__ == "__main__":
    asyncio.run(main())
