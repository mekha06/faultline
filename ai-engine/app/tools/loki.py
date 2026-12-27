
import time
from typing import Any

import httpx

from app.config import settings


class LokiError(RuntimeError):
    """Raised when a Loki query fails."""


class LokiClient:
    def __init__(self):
        self.base_url = settings.loki_url.rstrip("/")
        self.timeout = 15.0

    async def _request(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
    ) -> Any:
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
            raise LokiError(
                f"Loki request failed: {exc}"
            ) from exc

        if payload.get("status") != "success":
            raise LokiError(
                payload.get("error", "Unknown Loki error")
            )

        return payload["data"]

    async def get_labels(self) -> list[str]:
        return await self._request(
            "/loki/api/v1/labels"
        )

    async def query_range(
        self,
        expression: str,
        minutes: int = 15,
        limit: int = 100,
        direction: str = "backward",
    ) -> dict[str, Any]:

        if not 1 <= minutes <= 60:
            raise ValueError(
                "Time range must be between 1 and 60 minutes"
            )

        if not 1 <= limit <= 500:
            raise ValueError(
                "Log limit must be between 1 and 500"
            )

        if direction not in ("forward", "backward"):
            raise ValueError("Invalid query direction")

        end = time.time_ns()
        start = end - minutes * 60 * 1_000_000_000

        return await self._request(
            "/loki/api/v1/query_range",
            {
                "query": expression,
                "start": str(start),
                "end": str(end),
                "limit": limit,
                "direction": direction,
            },
        )

