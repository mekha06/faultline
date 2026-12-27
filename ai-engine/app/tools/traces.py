
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from app.tools.tempo import TempoClient


SERVICES = (
    "api-gateway",
    "user-service",
    "product-service",
    "order-service",
    "payment-service",
)

MAX_TRACE_LIMIT = 50
MAX_RETURNED_SPANS = 100

ALLOWED_ATTRIBUTES = {
    "http.request.method",
    "http.response.status_code",
    "http.route",
    "db.system.name",
    "db.operation.name",
    "nestjs.controller",
    "nestjs.callback",
    "server.address",
    "error.type",
}


class TracesTools:
    def __init__(self):
        self.client = TempoClient()

    def _service_filter(self, service: str) -> str:
        if service == "all":
            pattern = "|".join(SERVICES)
            return (
                f'resource.service.name =~ "{pattern}"'
            )

        if service not in SERVICES:
            raise ValueError(
                f"Unknown service: {service}. "
                f"Supported services: {', '.join(SERVICES)}"
            )

        return f'resource.service.name = "{service}"'

    def _normalize_id(self, trace_id: str) -> str:
        if not re.fullmatch(
            r"[a-fA-F0-9]{1,32}", trace_id
        ):
            raise ValueError("Invalid trace ID")

        normalized = trace_id.lower().zfill(32)

        if normalized == "0" * 32:
            raise ValueError("Trace ID cannot be all zeros")

        return normalized

    def _attributes(
        self,
        attributes: list[dict[str, Any]],
    ) -> dict[str, Any]:

        result = {}

        for attribute in attributes:
            key = attribute.get("key")
            value = attribute.get("value", {})

            for value_type in (
                "stringValue",
                "intValue",
                "doubleValue",
                "boolValue",
            ):
                if value_type in value:
                    result[key] = value[value_type]
                    break

        return result

    def _timestamp(self, timestamp_ns: Any) -> str | None:
        if not timestamp_ns:
            return None

        return datetime.fromtimestamp(
            int(timestamp_ns) / 1_000_000_000,
            tz=timezone.utc,
        ).isoformat()

    async def _search(
        self,
        expression: str,
        service: str,
        minutes: int,
        limit: int,
    ) -> dict[str, Any]:

        if not 1 <= limit <= MAX_TRACE_LIMIT:
            raise ValueError(
                f"Trace limit must be between 1 "
                f"and {MAX_TRACE_LIMIT}"
            )

        result = await self.client.search(
            query=expression,
            minutes=minutes,
            limit=limit,
        )

        traces = []

        for item in result.get("traces", []):
            traces.append({
                "trace_id": self._normalize_id(
                    item["traceID"]
                ),
                "root_service": item.get(
                    "rootServiceName"
                ),
                "root_operation": item.get(
                    "rootTraceName"
                ),
                "duration_ms": item.get(
                    "durationMs"
                ),
                "start_time": self._timestamp(
                    item.get("startTimeUnixNano")
                ),
                "service_stats": item.get(
                    "serviceStats", {}
                ),
            })

        return {
            "source": "tempo",
            "service": service,
            "query": expression,
            "minutes": minutes,
            "count": len(traces),
            "limit_reached": len(traces) >= limit,
            "traces": traces,
        }

    async def search_traces(
        self,
        service: str = "all",
        minutes: int = 15,
        limit: int = 10,
        exclude_health_checks: bool = True,
    ) -> dict[str, Any]:

        expression = self._service_filter(service)

        if exclude_health_checks:
            expression += (
                ' && span.http.route != "/health"'
                ' && span.http.route != "/ready"'
                ' && span.http.request.method != nil'
            )

        return await self._search(
            "{ " + expression + " }",
            service,
            minutes,
            limit,
        )

    async def get_slow_traces(
        self,
        service: str = "all",
        threshold_ms: int = 500,
        minutes: int = 15,
        limit: int = 10,
    ) -> dict[str, Any]:

        if not 1 <= threshold_ms <= 60000:
            raise ValueError(
                "Threshold must be between 1 and 60000 ms"
            )

        expression = (
            self._service_filter(service)
            + f" && duration > {threshold_ms}ms"
        )

        return await self._search(
            "{ " + expression + " }",
            service,
            minutes,
            limit,
        )

    async def get_error_traces(
        self,
        service: str = "all",
        minutes: int = 15,
        limit: int = 10,
    ) -> dict[str, Any]:

        expression = (
            self._service_filter(service)
            + " && (status = error "
            + "|| span.http.response.status_code >= 500)"
        )

        return await self._search(
            "{ " + expression + " }",
            service,
            minutes,
            limit,
        )

    def _parse_spans(
        self,
        trace: dict[str, Any],
    ) -> list[dict[str, Any]]:

        spans = []

        batches = trace.get(
            "batches",
            trace.get("resourceSpans", [])
        )

        for batch in batches:

            resource = self._attributes(
                batch.get("resource", {}).get(
                    "attributes", []
                )
            )

            service = resource.get(
                "service.name", "unknown"
            )

            scopes = batch.get(
                "scopeSpans",
                batch.get(
                    "instrumentationLibrarySpans", []
                )
            )

            for scope in scopes:
                for span in scope.get("spans", []):

                    attributes = self._attributes(
                        span.get("attributes", [])
                    )

                    start = int(
                        span.get("startTimeUnixNano", 0)
                    )

                    end = int(
                        span.get("endTimeUnixNano", 0)
                    )

                    status = span.get(
                        "status", {}
                    ).get("code", 0)

                    http_status = attributes.get(
                        "http.response.status_code"
                    )

                    try:
                        http_error = (
                            int(http_status) >= 500
                        )
                    except (TypeError, ValueError):
                        http_error = False

                    is_error = (
                        status in (
                            2,
                            "2",
                            "STATUS_CODE_ERROR",
                        )
                        or http_error
                    )

                    safe_attributes = {}

                    for key, value in attributes.items():
                        if key in ALLOWED_ATTRIBUTES:
                            safe_attributes[key] = (
                                value[:300]
                                if isinstance(value, str)
                                else value
                            )

                    spans.append({
                        "span_id": span.get("spanId"),
                        "parent_span_id": span.get(
                            "parentSpanId"
                        ),
                        "service": service,
                        "operation": str(
                            span.get("name", "unknown")
                        )[:300],
                        "kind": span.get("kind"),
                        "start_time_ns": start,
                        "end_time_ns": end,
                        "duration_ms": round(
                            max(0, end - start)
                            / 1_000_000,
                            3,
                        ),
                        "status": status,
                        "is_error": is_error,
                        "attributes": safe_attributes,
                    })

        return spans

    async def get_trace_by_id(
        self,
        trace_id: str,
    ) -> dict[str, Any]:

        trace_id = self._normalize_id(trace_id)

        raw_trace = await self.client.get_trace(
            trace_id
        )

        spans = self._parse_spans(raw_trace)

        if not spans:
            raise RuntimeError(
                "Trace retrieved but no spans were parsed"
            )

        spans.sort(
            key=lambda item: item["start_time_ns"]
        )

        services = sorted({
            span["service"] for span in spans
        })

        return {
            "source": "tempo",
            "trace_id": trace_id,
            "total_spans": len(spans),
            "services": services,
            "returned_spans": min(
                len(spans), MAX_RETURNED_SPANS
            ),
            "truncated": len(spans) > MAX_RETURNED_SPANS,
            "spans": spans[:MAX_RETURNED_SPANS],
        }

    async def analyze_trace(
        self,
        trace_id: str,
        slow_threshold_ms: int = 500,
    ) -> dict[str, Any]:

        if not 1 <= slow_threshold_ms <= 60000:
            raise ValueError(
                "Invalid slow span threshold"
            )

        trace_id = self._normalize_id(trace_id)

        raw_trace = await self.client.get_trace(
            trace_id
        )

        spans = self._parse_spans(raw_trace)

        if not spans:
            raise RuntimeError(
                "No spans available for analysis"
            )

        span_index = {
            span["span_id"]: span
            for span in spans
            if span["span_id"]
        }

        dependencies = set()

        for span in spans:
            parent = span_index.get(
                span["parent_span_id"]
            )

            if (
                parent
                and parent["service"] != span["service"]
            ):
                dependencies.add((
                    parent["service"],
                    span["service"],
                ))

        ranked_spans = sorted(
            spans,
            key=lambda item: item["duration_ms"],
            reverse=True,
        )

        error_spans = [
            span for span in ranked_spans
            if span["is_error"]
        ]

        slow_spans = [
            span for span in ranked_spans
            if span["duration_ms"] >= slow_threshold_ms
        ]

        trace_duration = (
            max(s["end_time_ns"] for s in spans)
            - min(s["start_time_ns"] for s in spans)
        ) / 1_000_000

        service_counts = Counter(
            span["service"] for span in spans
        )

        return {
            "source": "tempo",
            "trace_id": trace_id,
            "trace_duration_ms": round(
                trace_duration, 3
            ),
            "total_spans": len(spans),
            "services": sorted(service_counts),
            "span_count_by_service": dict(
                service_counts
            ),
            "error_span_count": len(error_spans),
            "slow_span_count": len(slow_spans),
            "slow_threshold_ms": slow_threshold_ms,
            "slowest_spans": ranked_spans[:10],
            "error_spans": error_spans[:20],
            "slow_spans": slow_spans[:20],
            "dependencies": [
                {
                    "from": source,
                    "to": target,
                }
                for source, target in sorted(
                    dependencies
                )
            ],
        }
