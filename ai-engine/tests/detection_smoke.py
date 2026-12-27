
import argparse
import asyncio

from app.detection.detector import IncidentDetector


async def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--expect-stopped",
        default=None,
    )

    args = parser.parse_args()

    detector = IncidentDetector()

    print("\n--- NetSentinel Incident Detection ---")

    result = await detector.scan()

    signals = result["signals"]

    print(
        "\nConditions evaluated:",
        len(result["checked"]),
    )

    print(
        "Anomalies detected:",
        len(signals),
    )

    print("\n--- Detection Signals ---")

    for signal in signals:

        print(
            signal.model_dump_json(
                indent=2
            )
        )

    if not signals:

        print("No anomalies detected.")

    print("\n--- Collection Errors ---")

    if result["errors"]:

        for error in result["errors"]:

            print(error)

    else:

        print("No collection errors.")

    assert result["checked"], (
        "No conditions were evaluated"
    )

    assert not result["errors"], (
        "Detection encountered collection errors"
    )

    if args.expect_stopped:

        assert any(
            signal.service == args.expect_stopped
            and signal.rule == "service_unavailable"
            for signal in signals
        ), "Expected stopped service was not detected"

    else:

        assert not any(
            signal.rule == "service_unavailable"
            for signal in signals
        ), "Unexpected unavailable service"

    print("\nIncident detection smoke test passed!")


if __name__ == "__main__":
    asyncio.run(main())
