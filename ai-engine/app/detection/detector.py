
import asyncio
import math

from typing import Any

from app.tools.metrics import MetricsTools
from app.tools.infrastructure import InfrastructureTools

from app.schemas.incident import DetectionSignal

from app.detection.rules import (
    APPLICATION_SERVICES,
    MONITORED_SERVICES,
    METRIC_RULES,
)


class IncidentDetector:

    def __init__(self):

        self.metrics = MetricsTools()

        self.infrastructure = InfrastructureTools()

    async def detect_infrastructure(self) -> dict:

        signals = []

        checked = set()

        errors = []

        try:

            summary = (
                await self.infrastructure
                .get_infrastructure_summary()
            )

        except Exception as exc:

            return {
                "signals": [],
                "checked": [],
                "errors": [
                    f"Infrastructure: {type(exc).__name__}"
                ],
            }

        for service in summary.get(
            "missing_services", []
        ):

            if service not in MONITORED_SERVICES:
                continue

            checked.add(
                f"service_unavailable:{service}"
            )

            signals.append(
                DetectionSignal(
                    rule="service_unavailable",
                    service=service,
                    severity="critical",
                    source="docker",
                    description=(
                        f"{service} container is missing."
                    ),
                    observed_value="missing",
                    threshold="running",
                )
            )

        for container in summary.get(
            "containers", []
        ):

            service = container.get("service")

            if service not in MONITORED_SERVICES:
                continue

            status = container.get("status")

            health = container.get("health")

            if not status or status == "unknown":
                continue

            checked.add(
                f"service_unavailable:{service}"
            )

            if status != "running":

                signals.append(
                    DetectionSignal(
                        rule="service_unavailable",
                        service=service,
                        severity="critical",
                        source="docker",
                        description=(
                            f"{service} container "
                            f"is {status}."
                        ),
                        observed_value=status,
                        threshold="running",
                    )
                )

                continue

            if health in ("healthy", "unhealthy"):

                checked.add(
                    f"unhealthy_container:{service}"
                )

            if health == "unhealthy":

                signals.append(
                    DetectionSignal(
                        rule="unhealthy_container",
                        service=service,
                        severity="high",
                        source="docker",
                        description=(
                            f"{service} is failing "
                            "Docker health checks."
                        ),
                        observed_value=health,
                        threshold="healthy",
                    )
                )

        if summary.get("inspection_failures", 0):

            errors.append(
                "One or more container inspections failed."
            )

        return {
            "signals": signals,
            "checked": sorted(checked),
            "errors": errors,
        }

    @staticmethod
    def parse_metric_samples(
        response: dict[str, Any],
    ) -> dict[str, float]:

        samples = {}

        data = response.get("data", {})

        for item in data.get("result", []):

            labels = item.get("metric", {})

            service = (
                labels.get("service_name")
                or labels.get(
                    "container_label_com_docker_compose_service"
                )
            )

            if service not in APPLICATION_SERVICES:
                continue

            value = item.get("value")

            if not value or len(value) < 2:
                continue

            try:

                number = float(value[1])

            except (TypeError, ValueError):

                continue

            if not math.isfinite(number):
                continue

            samples[service] = number

        return samples

    async def detect_metric_rule(
        self,
        rule: str,
        config: dict,
    ) -> dict:

        signals = []

        checked = []

        try:

            response = await self.metrics.get_metric(
                metric=config["metric"],
                service="all",
            )

            samples = self.parse_metric_samples(
                response
            )

        except Exception as exc:

            return {
                "signals": [],
                "checked": [],
                "errors": [
                    f"{rule}: {type(exc).__name__}"
                ],
            }

        threshold = config["threshold"]

        for service, value in samples.items():

            checked.append(
                f"{rule}:{service}"
            )

            if value <= threshold:
                continue

            signals.append(
                DetectionSignal(
                    rule=rule,
                    service=service,
                    severity=config["severity"],
                    source="prometheus",
                    description=(
                        f"{service}: {rule.replace('_', ' ')}. "
                        f"Observed {value:.3f} "
                        f"{config['unit']}; "
                        f"threshold {threshold}."
                    ),
                    observed_value=round(value, 4),
                    threshold=threshold,
                )
            )

        return {
            "signals": signals,
            "checked": checked,
            "errors": [],
        }

    async def scan(self) -> dict:

        tasks = [
            self.detect_infrastructure()
        ]

        for rule, config in METRIC_RULES.items():

            tasks.append(
                self.detect_metric_rule(
                    rule,
                    config,
                )
            )

        results = await asyncio.gather(
            *tasks
        )

        signals = []

        checked = set()

        errors = []

        for result in results:

            signals.extend(
                result["signals"]
            )

            checked.update(
                result["checked"]
            )

            errors.extend(
                result["errors"]
            )

        return {
            "signals": signals,
            "checked": sorted(checked),
            "errors": errors,
        }
