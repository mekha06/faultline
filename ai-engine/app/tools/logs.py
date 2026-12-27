
import json
import re
from datetime import datetime, timezone
from typing import Any

from app.tools.loki import LokiClient


SERVICES = (
    "api-gateway",
    "user-service",
    "product-service",
    "order-service",
    "payment-service",
)

SERVICE_PATTERN = "|".join(SERVICES)

MAX_LOG_LENGTH = 1000
MAX_LOG_LIMIT = 100


class LogsTools:
    def __init__(self):
        self.client = LokiClient()

    def _selector(self, service: str) -> str:
        if service == "all":
            return (
                f'{{service_name=~"{SERVICE_PATTERN}"}}'
            )

        if service not in SERVICES:
            raise ValueError(
                f"Unknown service: {service}. "
                f"Supported services: {', '.join(SERVICES)}"
            )

        return f'{{service_name="{service}"}}'

    def _parse_logs(
        self,
        result: dict[str, Any],
    ) -> list[dict[str, Any]]:

        entries = []

        for stream in result.get("result", []):
            labels = stream.get("stream", {})

            for timestamp_ns, raw_line, *_ in stream.get(
                "values", []
            ):
                timestamp = datetime.fromtimestamp(
                    int(timestamp_ns) / 1_000_000_000,
                    tz=timezone.utc,
                ).isoformat()

                entry = {
                    "timestamp": timestamp,
                    "timestamp_ns": timestamp_ns,
                    "service": labels.get(
                        "service_name", "unknown"
                    ),
                    "container": labels.get("container"),
                    "level": labels.get(
                        "detected_level", "unknown"
                    ),
                }

                try:
                    parsed = json.loads(raw_line)

                    if not isinstance(parsed, dict):
                        raise ValueError(
                            "Log is not a JSON object"
                        )

                    entry["level"] = parsed.get(
                        "level", entry["level"]
                    )

                    entry["message"] = str(
                        parsed.get("message", raw_line)
                    )[:MAX_LOG_LENGTH]

                    allowed_fields = (
                        "method",
                        "path",
                        "statusCode",
                        "durationMs",
                        "traceId",
                        "spanId",
                        "faultType",
                        "delayMs",
                    )

                    for field in allowed_fields:
                        if field in parsed:
                            value = parsed[field]

                            if isinstance(value, str):
                                value = value[:MAX_LOG_LENGTH]

                            if isinstance(
                                value,
                                (str, int, float, bool)
                            ):
                                entry[field] = value

                except (json.JSONDecodeError, ValueError):
                    entry["message"] = raw_line[
                        :MAX_LOG_LENGTH
                    ]

                entries.append(entry)

        entries.sort(
            key=lambda item: int(item["timestamp_ns"]),
            reverse=True,
        )

        return entries

    async def _execute(
        self,
        expression: str,
        service: str,
        minutes: int,
        limit: int,
    ) -> dict[str, Any]:

        if not 1 <= limit <= MAX_LOG_LIMIT:
            raise ValueError(
                f"Log limit must be between 1 "
                f"and {MAX_LOG_LIMIT}"
            )

        result = await self.client.query_range(
            expression=expression,
            minutes=minutes,
            limit=limit,
        )

        logs = self._parse_logs(result)

        return {
            "source": "loki",
            "service": service,
            "query": expression,
            "minutes": minutes,
            "count": len(logs),
            "limit_reached": len(logs) >= limit,
            "logs": logs,
        }

    async def get_recent_logs(
        self,
        service: str = "all",
        minutes: int = 15,
        limit: int = 20,
    ) -> dict[str, Any]:

        expression = self._selector(service)

        return await self._execute(
            expression, service, minutes, limit
        )

    async def get_error_logs(
        self,
        service: str = "all",
        minutes: int = 15,
        limit: int = 20,
    ) -> dict[str, Any]:

        expression = (
            self._selector(service)
            + r' |~ "(?i)error|exception|fatal|timeout|failed"'
        )

        return await self._execute(
            expression, service, minutes, limit
        )

    async def get_warning_logs(
        self,
        service: str = "all",
        minutes: int = 15,
        limit: int = 20,
    ) -> dict[str, Any]:

        expression = (
            self._selector(service)
            + r' |~ "(?i)warn|warning"'
        )

        return await self._execute(
            expression, service, minutes, limit
        )

    async def search_logs(
        self,
        keyword: str,
        service: str = "all",
        minutes: int = 15,
        limit: int = 20,
    ) -> dict[str, Any]:

        if not keyword.strip() or len(keyword) > 200:
            raise ValueError(
                "Keyword must contain 1 to 200 characters"
            )

        expression = (
            self._selector(service)
            + " |= "
            + json.dumps(keyword, ensure_ascii=False)
        )

        return await self._execute(
            expression, service, minutes, limit
        )

    async def get_logs_by_trace_id(
        self,
        trace_id: str,
        minutes: int = 15,
        limit: int = 50,
    ) -> dict[str, Any]:

        if not re.fullmatch(
            r"[a-fA-F0-9]{32}", trace_id
        ):
            raise ValueError(
                "Trace ID must contain 32 hexadecimal characters"
            )

        expression = (
            self._selector("all")
            + ' | json | traceId = '
            + json.dumps(trace_id.lower())
            + ' | __error__ = ""'
        )

        return await self._execute(
            expression, "all", minutes, limit
        )
