
import asyncio
import hmac
import subprocess
import time
from collections.abc import Callable

from datetime import datetime, timezone, timedelta
from pathlib import Path

from app.schemas.remediation import RemediationRequest
from app.remediation.policy import RemediationPolicy
from app.remediation.approval import (
    calculate_approval_fingerprint,
)
from app.tools.infrastructure import InfrastructureTools


PROJECT_ROOT = Path(__file__).resolve().parents[3]

COMMAND_TIMEOUT_SECONDS = 60
APPROVAL_VALIDITY_MINUTES = 10


class RemediationExecutor:

    def __init__(self):
        self.policy = RemediationPolicy()
        self.infrastructure = InfrastructureTools()

        self._execution_lock = asyncio.Lock()
        self._executed_requests: set[str] = set()
        self.execution_guard: Callable[[RemediationRequest], bool] | None = None
        self.status_callback: Callable[[RemediationRequest], None] | None = None

    def _notify_status(self, request: RemediationRequest) -> None:
        if self.status_callback is not None:
            self.status_callback(request)

    @staticmethod
    def utc_now():
        return datetime.now(timezone.utc)

    @staticmethod
    def failure(message):
        return {
            "success": False,
            "message": message,
        }

    def _run_command(self, command: list[str]):

        started = time.monotonic()

        try:
            result = subprocess.run(
                command,
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                timeout=COMMAND_TIMEOUT_SECONDS,
                shell=False,
            )

            return {
                "success": result.returncode == 0,
                "command": command,
                "return_code": result.returncode,
                "stdout": result.stdout.strip()[:2000],
                "stderr": result.stderr.strip()[:2000],
                "duration_seconds": round(
                    time.monotonic() - started, 3
                ),
            }

        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "command": command,
                "message": "Docker command timed out.",
                "outcome_uncertain": True,
            }

        except OSError as exc:
            return {
                "success": False,
                "command": command,
                "message": (
                    f"Command execution failed: "
                    f"{type(exc).__name__}"
                ),
            }

    async def execute(
        self,
        request: RemediationRequest,
    ) -> dict:

        async with self._execution_lock:

            # 1. Verify approval status.
            if request.status != "approved":
                return self.failure(
                    "Remediation request is not approved."
                )

            # 2. Verify human approval information.
            if (
                not request.approved_by
                or not request.approved_by.strip()
                or request.approved_at is None
            ):
                return self.failure(
                    "Human approval information is missing."
                )

            # 3. Validate timestamps.
            if request.approved_at.utcoffset() is None:
                return self.failure(
                    "Approval timestamp must include timezone."
                )

            if request.created_at.utcoffset() is None:
                return self.failure(
                    "Creation timestamp must include timezone."
                )

            now = self.utc_now()

            if (
                request.approved_at > now
                or request.approved_at < request.created_at
            ):
                return self.failure(
                    "Invalid approval timestamp."
                )

            # 4. Check approval expiry.
            approval_age = now - request.approved_at

            if approval_age > timedelta(
                minutes=APPROVAL_VALIDITY_MINUTES
            ):
                request.status = "expired"
                request.completed_at = now
                self._notify_status(request)

                return self.failure(
                    "Human approval has expired."
                )

            # 5. Prevent duplicate execution.
            if (
                request.remediation_id
                in self._executed_requests
            ):
                return self.failure(
                    "Remediation request has already been executed."
                )

            # 6. Validate the approval fingerprint.
            if not request.approval_fingerprint:
                return self.failure(
                    "Approval fingerprint is missing."
                )

            expected_fingerprint = (
                calculate_approval_fingerprint(request)
            )

            if not hmac.compare_digest(
                request.approval_fingerprint,
                expected_fingerprint,
            ):
                return self.failure(
                    "Request was modified after approval."
                )

            # Preserve the validated approval fingerprint.
            validated_fingerprint = (
                request.approval_fingerprint
            )

            # 7. Revalidate the safety policy.
            decision = self.policy.evaluate(request)

            if not decision.allowed or not decision.command:
                return self.failure(decision.reason)

            # 8. Inspect the target container.
            try:
                container = (
                    await self.infrastructure.inspect_container(
                        request.service
                    )
                )

            except Exception as exc:
                return self.failure(
                    "Unable to inspect target container: "
                    f"{type(exc).__name__}"
                )

            # 9. Revalidate approval after asynchronous inspection.
            if (
                request.status != "approved"
                or not request.approval_fingerprint
                or not hmac.compare_digest(
                    request.approval_fingerprint,
                    validated_fingerprint,
                )
                or not hmac.compare_digest(
                    request.approval_fingerprint,
                    calculate_approval_fingerprint(request),
                )
            ):
                return self.failure(
                    "Approval changed before execution."
                )

            # 10. Validate the current container state.
            current_status = container.get("status")

            if request.action == "start_service":

                if current_status not in (
                    "exited",
                    "created",
                ):
                    return self.failure(
                        "Start is permitted only for "
                        "stopped or created containers."
                    )

            elif request.action == "restart_service":

                if current_status != "running":
                    return self.failure(
                        "Restart requires a running container."
                    )

            elif request.action == "clear_injected_fault":

                if current_status != "running":
                    return self.failure(
                        "Fault removal requires a running container."
                    )

            # 11. Recheck approval expiry.
            if (
                self.utc_now() - request.approved_at
                > timedelta(minutes=APPROVAL_VALIDITY_MINUTES)
            ):
                request.status = "expired"
                request.completed_at = self.utc_now()
                self._notify_status(request)

                return self.failure(
                    "Approval expired before execution."
                )

            if self.execution_guard is not None and not self.execution_guard(request):
                return self.failure(
                    "Incident is no longer the canonical active incident."
                )

            # 12. Prevent repeated execution within this instance.
            self._executed_requests.add(
                request.remediation_id
            )

            # 13. Update execution status.
            request.status = "executing"
            request.execution_started_at = self.utc_now()
            self._notify_status(request)

            # 14. Execute the permitted Docker command.
            result = await asyncio.to_thread(
                self._run_command,
                decision.command,
            )

            # 15. Record the execution result.
            request.execution_completed_at = self.utc_now()
            request.execution_result = result

            # 16. Update the remediation lifecycle.
            if result.get("success"):
                request.status = "verifying"

            else:
                request.status = "failed"
                request.completed_at = self.utc_now()

                request.error = (
                    result.get("message")
                    or "Docker command failed."
                )

            self._notify_status(request)

            return result
