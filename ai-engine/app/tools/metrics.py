import time
from typing import Any

from app.tools.prometheus import PrometheusClient


SERVICES = (
    "api-gateway",
    "user-service",
    "product-service",
    "order-service",
    "payment-service",
)

SERVICE_PATTERN = "|".join(SERVICES)


class MetricsTools:
    def __init__(self):
        self.client = PrometheusClient()

    def _service_pattern(self, service: str) -> str:
        if service == "all":
            return SERVICE_PATTERN

        if service not in SERVICES:
            raise ValueError(
                f"Unknown service: {service}. "
                f"Supported services: {', '.join(SERVICES)}"
            )

        return service

    def _expressions(self, service: str) -> dict[str, str]:
        pattern = self._service_pattern(service)

        http_filter = (
            f'service_name=~"{pattern}"'
        )

        container_filter = (
            'job="cadvisor",'
            'container_label_com_docker_compose_project="netsentinel",'
            f'container_label_com_docker_compose_service=~"{pattern}"'
        )

        request_count = (
            "http_server_request_duration_seconds_count"
        )

        request_sum = (
            "http_server_request_duration_seconds_sum"
        )

        request_rate = (
            f"sum by (service_name) "
            f"(rate({request_count}{{{http_filter}}}[5m]))"
        )

        error_rate = (
            f"sum by (service_name) "
            f"(rate({request_count}{{{http_filter},"
            'http_response_status_code=~"5.."}[5m]))'
        )

        return {
            "request_rate": request_rate,

            "average_latency": (
                f"1000 * sum by (service_name) "
                f"(rate({request_sum}{{{http_filter}}}[5m]))"
                f" / ({request_rate})"
            ),

            "http_error_rate": (
                f"({error_rate}) or (0 * ({request_rate}))"
            ),

            "cpu_usage": (
                "100 * sum by "
                "(container_label_com_docker_compose_service) "
                f"(rate(container_cpu_usage_seconds_total"
                f"{{{container_filter}}}[1m]))"
            ),

            "memory_usage": (
                "sum by "
                "(container_label_com_docker_compose_service) "
                f"(container_memory_working_set_bytes"
                f"{{{container_filter}}}) / 1048576"
            ),

            "telemetry_availability": (
                f"count by (service_name) "
                f"({request_count}{{{http_filter}}}) > bool 0"
            ),
        }

    async def get_metric(
        self,
        metric: str,
        service: str = "all",
    ) -> dict[str, Any]:

        expressions = self._expressions(service)

        if metric not in expressions:
            raise ValueError(f"Unsupported metric: {metric}")

        result = await self.client.query(
            expressions[metric]
        )

        return {
            "source": "prometheus",
            "metric": metric,
            "service": service,
            "query": expressions[metric],
            "data": result,
        }

    async def get_request_rate(self, service="all"):
        return await self.get_metric(
            "request_rate", service
        )

    async def get_average_latency(self, service="all"):
        return await self.get_metric(
            "average_latency", service
        )

    async def get_http_error_rate(self, service="all"):
        return await self.get_metric(
            "http_error_rate", service
        )

    async def get_cpu_usage(self, service="all"):
        return await self.get_metric(
            "cpu_usage", service
        )

    async def get_memory_usage(self, service="all"):
        return await self.get_metric(
            "memory_usage", service
        )

    async def get_telemetry_availability(self, service="all"):
        return await self.get_metric(
            "telemetry_availability", service
        )

    async def get_metric_history(
        self,
        metric: str,
        service: str = "all",
        minutes: int = 15,
        step: int = 30,
    ) -> dict[str, Any]:

        if not 1 <= minutes <= 60:
            raise ValueError(
                "History must be between 1 and 60 minutes"
            )

        if not 15 <= step <= 300:
            raise ValueError(
                "Step must be between 15 and 300 seconds"
            )

        expressions = self._expressions(service)

        if metric not in expressions:
            raise ValueError(f"Unsupported metric: {metric}")

        end = time.time()
        start = end - minutes * 60

        result = await self.client.query_range(
            expression=expressions[metric],
            start=start,
            end=end,
            step=step,
        )

        return {
            "source": "prometheus",
            "metric": metric,
            "service": service,
            "query": expressions[metric],
            "start": start,
            "end": end,
            "step": step,
            "data": result,
        }