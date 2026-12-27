
import asyncio

from app.workflows.investigation import (
    investigate,
    MAX_MODEL_ROUNDS,
    MAX_TOOL_CALLS,
)


async def main():

    print(
        "\n--- NetSentinel Autonomous Investigation ---"
    )

    query = (
        "Investigate the current health of "
        "the payment-service. Determine whether "
        "there is evidence of an active operational "
        "incident. Collect relevant infrastructure "
        "and application telemetry before concluding."
    )

    print(f"\nQuery: {query}")

    result = await investigate(query)

    print("\n--- Investigation Metadata ---")

    print(
        "Investigation ID:",
        result["investigation_id"],
    )

    print("Status:", result["status"])

    print("Started:", result["started_at"])

    print("Completed:", result["completed_at"])

    print(
        "Model rounds:",
        result["model_rounds"],
    )

    print(
        "Tool calls:",
        result["tool_calls"],
    )

    print(
        "Termination:",
        result["termination_reason"],
    )

    print("\n--- Evidence Collected ---")

    for entry in result["evidence"]:

        print(
            f'{entry["evidence_id"]} | '
            f'{entry["tool"]} | '
            f'Success: {entry["success"]}'
        )

    print("\n--- Final Investigation Report ---")

    print(result["final_report"])

    assert result["status"] in (
        "completed",
        "budget_exhausted",
    )

    assert result["tool_calls"] > 0

    assert result["tool_calls"] <= MAX_TOOL_CALLS

    assert (
        result["model_rounds"]
        <= MAX_MODEL_ROUNDS
    )

    assert any(
        entry["success"]
        for entry in result["evidence"]
    )

    assert result["final_report"].strip()

    print(
        "\nLangGraph investigation smoke test passed!"
    )


if __name__ == "__main__":
    asyncio.run(main())
