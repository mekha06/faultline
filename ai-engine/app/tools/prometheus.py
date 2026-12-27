from typing import Any

import httpx

from app.config import settings


class PrometheusError(RuntimeError):
    """Raised when a Prometheus query fails."""


class PrometheusClient:
    def __init__(self):
        self.base_url = settings.prometheus_url.rstrip("/")
        self.timeout = 15.0

    async def _request(
        self,
        endpoint: str,
        params: dict[str, Any],
    ) -> dict[str, Any]:

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout
            ) as client:
                response = await client.get(
                    f"{self.base_url}{endpoint}",
                    params=params,
                )

                response.raise_for_status()
                payload = response.json()

        except (httpx.HTTPError, ValueError) as exc:
            raise PrometheusError(
                f"Prometheus request failed: {exc}"
            ) from exc

        if payload.get("status") != "success":
            raise PrometheusError(
                payload.get("error", "Unknown Prometheus error")
            )

        return payload["data"]

    async def query(
        self,
        expression: str,
        timestamp: float | None = None,
    ) -> dict[str, Any]:

        params = {"query": expression}

        if timestamp is not None:
            params["time"] = timestamp

        return await self._request(
            "/api/v1/query",
            params,
        )

    async def query_range(
        self,
        expression: str,
        start: float,
        end: float,
        step: int = 30,
    ) -> dict[str, Any]:

        if start >= end:
            raise ValueError("Start must be before end")

        if step <= 0:
            raise ValueError("Step must be positive")

        return await self._request(
            "/api/v1/query_range",
            {
                "query": expression,
                "start": start,
                "end": end,
                "step": step,
            },
        )