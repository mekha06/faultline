
import asyncio
import json
from tempfile import TemporaryDirectory

from app.workflows.investigation import investigate


async def main():

    query = (
        "Customers are experiencing problems during "
        "checkout and order processing in MiniCommerce. "
        "Investigate the current operational state, "
        "identify the affected services and determine "
        "the most probable root cause using live evidence. "
        "Recommend remediation and recovery verification."
    )

    print("\n--- NetSentinel Incident Investigation ---")

    print(f"\nReported symptom: {query}")

    result = await investigate(query)

    print("\n--- Investigation Metadata ---")

    print("ID:", result["investigation_id"])
    print("Status:", result["status"])
    print("Started:", result["started_at"])
    print("Completed:", result["completed_at"])
    print("Model rounds:", result["model_rounds"])
    print("Tool calls:", result["tool_calls"])
    print("Termination:", result["termination_reason"])

    print("\n--- Evidence Collected ---")

    for entry in result["evidence"]:

        print(
            f'{entry["evidence_id"]} | '
            f'{entry["tool"]} | '
            f'Success: {entry["success"]}'
        )

    print("\n--- Final Investigation Report ---")

    print(result["final_report"])

    report = {
        key: value
        for key, value in result.items()
        if key != "messages"
    }

    with TemporaryDirectory(prefix="netsentinel-investigation-smoke-") as output_directory:
        output_file = f'{output_directory}/{result["investigation_id"]}.json'
        with open(output_file, "w", encoding="utf-8") as report_file:
            report_file.write(json.dumps(report, indent=2, ensure_ascii=False, default=str))
        print(f"\nTemporary report saved to: {output_file}")

    assert result["tool_calls"] > 0

    assert any(
        entry["success"]
        for entry in result["evidence"]
    )

    assert result["final_report"].strip()

    print("\nIncident investigation execution completed!")


if __name__ == "__main__":
    asyncio.run(main())
