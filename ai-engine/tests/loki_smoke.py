
import asyncio
import json

from app.tools.loki import LokiClient


async def main():
    client = LokiClient()

    print("\n--- Available Labels ---")

    labels = await client.get_labels()
    print(json.dumps(labels, indent=2))

    print("\n--- Recent Payment Service Logs ---")

    result = await client.query_range(
        expression='{service_name="payment-service"}',
        minutes=15,
        limit=5,
    )

    print(json.dumps(result, indent=2))

    streams = result.get("result", [])

    total_logs = sum(
        len(stream.get("values", []))
        for stream in streams
    )

    print(f"\nTotal log entries: {total_logs}")

    if total_logs == 0:
        raise RuntimeError(
            "No recent payment-service logs found. "
            "Generate application traffic and retry."
        )

    print("\nLoki smoke test passed!")


if __name__ == "__main__":
    asyncio.run(main())
