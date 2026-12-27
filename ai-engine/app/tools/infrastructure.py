
import asyncio
import json
import re
import subprocess

from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[3]

PROJECT_NAME = "netsentinel"

SERVICES = (
    "api-gateway",
    "user-service",
    "product-service",
    "order-service",
    "payment-service",
    "postgres",
    "redis",
    "otel-collector",
    "prometheus",
    "grafana",
    "loki",
    "alloy",
    "tempo",
    "cadvisor",
)

APPLICATION_SERVICES = (
    "api-gateway",
    "user-service",
    "product-service",
    "order-service",
    "payment-service",
)


class InfrastructureError(RuntimeError):
    """Raised when infrastructure inspection fails."""


class InfrastructureTools:

    def __init__(self):
        self.project_root = PROJECT_ROOT
        self.timeout = 20

    def _validate_service(self, service: str):

        if service not in SERVICES:
            raise ValueError(
                f"Unknown service: {service}. "
                f"Supported services: {', '.join(SERVICES)}"
            )

    def _execute(
        self,
        command: list[str],
    ) -> str:

        try:
            result = subprocess.run(
                command,
                cwd=self.project_root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout,
                check=True,
                shell=False,
            )

            return result.stdout.strip()

        except FileNotFoundError as exc:
            raise InfrastructureError(
                "Docker CLI was not found"
            ) from exc

        except subprocess.TimeoutExpired as exc:
            raise InfrastructureError(
                "Docker inspection timed out"
            ) from exc

        except subprocess.CalledProcessError as exc:
            raise InfrastructureError(
                f"Docker command failed "
                f"with exit code {exc.returncode}"
            ) from exc

    def _parse_json_output(
        self,
        output: str,
    ) -> list[dict[str, Any]]:

        if not output:
            return []

        try:
            parsed = json.loads(output)

            if isinstance(parsed, list):
                return parsed

            if isinstance(parsed, dict):
                return [parsed]

        except json.JSONDecodeError:
            pass

        # Support newline-delimited JSON output.
        try:
            return [
                json.loads(line)
                for line in output.splitlines()
                if line.strip()
            ]

        except json.JSONDecodeError as exc:
            raise InfrastructureError(
                "Invalid Docker JSON response"
            ) from exc

    async def list_containers(
        self,
    ) -> dict[str, Any]:

        output = await asyncio.to_thread(
            self._execute,
            [
                "docker",
                "compose",
                "-p",
                PROJECT_NAME,
                "ps",
                "-a",
                "--format",
                "json",
            ],
        )

        records = self._parse_json_output(output)

        containers = []

        for record in records:

            service = record.get("Service")

            if service not in SERVICES:
                continue

            containers.append({
                "id": record.get("ID"),
                "name": record.get("Name"),
                "service": service,
                "image": record.get("Image"),
                "state": record.get("State"),
                "health": (
                    record.get("Health")
                    or "not_configured"
                ),
                "status": record.get("Status"),
                "exit_code": record.get("ExitCode"),
            })

        containers.sort(
            key=lambda item: item["service"]
        )

        discovered = {
            item["service"]
            for item in containers
        }

        return {
            "source": "docker",
            "project": PROJECT_NAME,
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),
            "count": len(containers),
            "missing_services": sorted(
                set(SERVICES) - discovered
            ),
            "containers": containers,
        }

    async def _inspect_by_id(
        self,
        container: dict[str, Any],
    ) -> dict[str, Any]:

        container_id = container.get("id")

        if not isinstance(container_id, str):
            raise InfrastructureError(
                "Missing container ID"
            )

        if not re.fullmatch(
            r"[a-fA-F0-9]{12,64}",
            container_id,
        ):
            raise InfrastructureError(
                "Invalid container ID"
            )

        # Retrieve only state and restart information.
        # Do not expose environment variables or secrets.

        template = (
            '{"state":{{json .State}},'
            '"restart_count":{{json .RestartCount}}}'
        )

        output = await asyncio.to_thread(
            self._execute,
            [
                "docker",
                "inspect",
                "--type",
                "container",
                "--format",
                template,
                container_id,
            ],
        )

        try:
            inspection = json.loads(output)

        except json.JSONDecodeError as exc:
            raise InfrastructureError(
                "Invalid container inspection response"
            ) from exc

        state = inspection.get("state", {})
        health = state.get("Health") or {}

        health_checks = []

        for check in health.get("Log", [])[-5:]:

            health_checks.append({
                "start": check.get("Start"),
                "end": check.get("End"),
                "exit_code": check.get("ExitCode"),
            })

        return {
            "source": "docker",
            "container_id": container_id,
            "container_name": container["name"],
            "service": container["service"],
            "status": state.get("Status"),
            "running": state.get("Running"),
            "paused": state.get("Paused"),
            "restarting": state.get("Restarting"),
            "oom_killed": state.get("OOMKilled"),
            "dead": state.get("Dead"),
            "exit_code": state.get("ExitCode"),
            "restart_count": inspection.get(
                "restart_count"
            ),
            "started_at": state.get("StartedAt"),
            "finished_at": state.get("FinishedAt"),
            "has_state_error": bool(
                state.get("Error")
            ),
            "health": {
                "status": health.get(
                    "Status", "not_configured"
                ),
                "failing_streak": health.get(
                    "FailingStreak"
                ),
                "recent_checks": health_checks,
            },
        }

    async def inspect_container(
        self,
        service: str,
    ) -> dict[str, Any]:

        self._validate_service(service)

        result = await self.list_containers()

        matches = [
            container
            for container in result["containers"]
            if container["service"] == service
        ]

        if not matches:
            raise InfrastructureError(
                f"No container found for {service}"
            )

        if len(matches) > 1:
            raise InfrastructureError(
                f"Multiple containers found for {service}. "
                "Replica-specific inspection is not supported."
            )

        return await self._inspect_by_id(matches[0])

    async def get_container_health(
        self,
        service: str,
    ) -> dict[str, Any]:

        inspection = await self.inspect_container(
            service
        )

        return {
            "source": "docker",
            "service": service,
            "running": inspection["running"],
            "status": inspection["status"],
            "health": inspection["health"],
        }

    async def _inspect_all(
        self,
    ) -> dict[str, Any]:

        discovery = await self.list_containers()

        semaphore = asyncio.Semaphore(4)

        async def inspect_one(container):

            async with semaphore:
                try:
                    return await self._inspect_by_id(
                        container
                    )

                except InfrastructureError as exc:
                    return {
                        "service": container["service"],
                        "container_name": container["name"],
                        "inspection_error": str(exc),
                    }

        inspections = await asyncio.gather(
            *[
                inspect_one(container)
                for container in discovery["containers"]
            ]
        )

        return {
            "missing_services": discovery[
                "missing_services"
            ],
            "containers": inspections,
        }

    async def get_restart_counts(
        self,
    ) -> dict[str, Any]:

        result = await self._inspect_all()

        restarts = []
        inspection_errors = []

        for container in result["containers"]:

            if "inspection_error" in container:
                inspection_errors.append(container)
                continue

            restarts.append({
                "service": container["service"],
                "container_name": container[
                    "container_name"
                ],
                "restart_count": container[
                    "restart_count"
                ],
                "started_at": container["started_at"],
                "oom_killed": container["oom_killed"],
            })

        restarts.sort(
            key=lambda item: (
                item["restart_count"] or 0
            ),
            reverse=True,
        )

        return {
            "source": "docker",
            "containers_with_restarts": sum(
                1 for item in restarts
                if (item["restart_count"] or 0) > 0
            ),
            "missing_services": result[
                "missing_services"
            ],
            "inspection_errors": inspection_errors,
            "containers": restarts,
        }

    def _identify_issues(
        self,
        container: dict[str, Any],
    ) -> list[str]:

        if "inspection_error" in container:
            return ["Inspection failed"]

        issues = []

        if container["running"] is False:
            issues.append("Container is not running")

        if container["paused"]:
            issues.append("Container is paused")

        if container["restarting"]:
            issues.append("Container is restarting")

        if container["dead"]:
            issues.append("Container is dead")

        if container["oom_killed"]:
            issues.append("OOM kill recorded")

        health_status = container["health"]["status"]

        if health_status == "unhealthy":
            issues.append("Docker health check is failing")

        if health_status == "starting":
            issues.append("Health check is still starting")

        if (
            container["running"] is False
            and container["exit_code"] not in (0, None)
        ):
            issues.append(
                f"Non-zero exit code: "
                f"{container['exit_code']}"
            )

        if container["has_state_error"]:
            issues.append("Docker state error recorded")

        return issues

    async def get_unhealthy_containers(
        self,
    ) -> dict[str, Any]:

        result = await self._inspect_all()

        unhealthy = []
        inspection_errors = []

        for container in result["containers"]:

            if "inspection_error" in container:
                inspection_errors.append(container)
                continue

            issues = self._identify_issues(container)

            if issues:
                unhealthy.append({
                    **container,
                    "issues": issues,
                })

        return {
            "source": "docker",
            "count": len(unhealthy),
            "missing_services": result[
                "missing_services"
            ],
            "inspection_errors": inspection_errors,
            "containers": unhealthy,
        }

    async def get_infrastructure_summary(
        self,
    ) -> dict[str, Any]:

        result = await self._inspect_all()

        summary = {
            "source": "docker",
            "project": PROJECT_NAME,
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),
            "total_containers": len(
                result["containers"]
            ),
            "running": 0,
            "not_running": 0,
            "healthy": 0,
            "unhealthy": 0,
            "starting": 0,
            "health_not_configured": 0,
            "health_unknown": 0,
            "containers_with_restarts": 0,
            "oom_killed": 0,
            "inspection_failures": 0,
            "missing_services": result[
                "missing_services"
            ],
            "issues": [],
            "containers": [],
        }

        for container in result["containers"]:

            service = container["service"]

            if "inspection_error" in container:

                summary["inspection_failures"] += 1

                summary["issues"].append({
                    "service": service,
                    "issues": ["Inspection failed"],
                })

                continue

            if container["running"]:
                summary["running"] += 1
            else:
                summary["not_running"] += 1

            health = container["health"]["status"]

            if health == "healthy":
                summary["healthy"] += 1

            elif health == "unhealthy":
                summary["unhealthy"] += 1

            elif health == "starting":
                summary["starting"] += 1

            elif health == "not_configured":
                summary["health_not_configured"] += 1

            else:
                summary["health_unknown"] += 1

            if (container["restart_count"] or 0) > 0:
                summary["containers_with_restarts"] += 1

            if container["oom_killed"]:
                summary["oom_killed"] += 1

            issues = self._identify_issues(container)

            if issues:
                summary["issues"].append({
                    "service": service,
                    "issues": issues,
                })

            summary["containers"].append({
                "service": service,
                "status": container["status"],
                "health": health,
                "restart_count": container[
                    "restart_count"
                ],
                "oom_killed": container["oom_killed"],
            })

        if summary["missing_services"]:

            summary["issues"].append({
                "services": summary["missing_services"],
                "issues": ["Expected containers missing"],
            })

        if summary["issues"]:
            summary["overall_status"] = "needs_review"

        elif (
            summary["health_not_configured"] > 0
            or summary["health_unknown"] > 0
        ):
            summary["overall_status"] = (
                "running_with_partial_health_coverage"
            )

        else:
            summary["overall_status"] = "healthy"

        return summary
