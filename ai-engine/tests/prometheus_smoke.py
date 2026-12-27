import asyncio
import json
import time

from app.tools.prometheus import PrometheusClient


async def main():
    client = PrometheusClient()

    print("Testing Prometheus instant query...\n")

    result = await client.query("up")

    print(json.dumps(result, indent=2))

    print("\nTesting Prometheus range query...\n")

    end = time.time()
    start = end - 300

    history = await client.query_range(
        expression="up",
        start=start,
        end=end,
        step=30,
    )

    print(json.dumps(history, indent=2))

    print("\nPrometheus API tests completed successfully!")


if __name__ == "__main__":
    asyncio.run(main())