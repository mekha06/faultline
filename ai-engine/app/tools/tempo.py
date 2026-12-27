
import re
import time
from typing import Any

import httpx

from app.config import settings


class TempoError(RuntimeError):
    """Raised when a Tempo request fails."""


class TempoClient:
    def __init__(self):
        self.base_url = settings.tempo_url.rstrip("/")
        self.timeout = 20.0

    async def _request(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout
            ) as client:

                response = await client.get(
                    f"{self.base_url}{endpoint}",
                    params=params,
                    headers={
                        "Accept": "application/json"
                    },
                )

                response.raise_for_status()

                return response.json()

        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                raise TempoError(
                    "Requested trace or resource not found"
                ) from exc

            raise TempoError(
                f"Tempo HTTP error: "
                f"{exc.response.status_code}"
            ) from exc

        except (httpx.HTTPError, ValueError) as exc:
            raise TempoError(
                f"Tempo request failed: {exc}"
            ) from exc

    async def get_tags(self) -> list[str]:

        result = await self._request(
            "/api/search/tags"
        )

        return result.get("tagNames", [])

    async def search(
        self,
        query: str,
        minutes: int = 15,
        limit: int = 20,
    ) -> dict[str, Any]:

        if not 1 <= minutes <= 60:
            raise ValueError(
                "Time range must be between 1 and 60 minutes"
            )

        if not 1 <= limit <= 100:
            raise ValueError(
                "Trace limit must be between 1 and 100"
            )

        if not query.strip():
            raise ValueError(
                "TraceQL query cannot be empty"
            )

        end = int(time.time())
        start = end - minutes * 60

        return await self._request(
            "/api/search",
            {
                "q": query,
                "start": start,
                "end": end,
                "limit": limit,
            },
        )

    async def get_trace(
        self,
        trace_id: str,
    ) -> dict[str, Any]:

        if not re.fullmatch(
            r"[a-fA-F0-9]{1,32}", trace_id
        ):
            raise ValueError(
                "Trace ID must contain 1 to 32 hexadecimal characters"
            )

        # Restore omitted leading zeros.
        normalized_id = trace_id.lower().zfill(32)

        # Reject invalid all-zero trace IDs.
        if normalized_id == "0" * 32:
            raise ValueError(
                "Trace ID cannot be all zeros"
            )

        return await self._request(
            f"/api/traces/{normalized_id}"
        )
