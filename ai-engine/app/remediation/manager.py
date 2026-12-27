
import asyncio
from pathlib import Path

from datetime import datetime, timezone

from app.schemas.incident import Incident
from app.schemas.remediation import RemediationRequest

from app.remediation.policy import RemediationPolicy
from app.remediation.approval import ApprovalManager
from app.remediation.executor import RemediationExecutor
from app.remediation.verification import RecoveryVerifier
from app.remediation.audit import RemediationAudit


class RemediationManager:

    def __init__(self, audit_directory=None, report_root=None):

        self.policy = RemediationPolicy()
        self.approval = ApprovalManager()
        self.executor = RemediationExecutor()
        self.verifier = RecoveryVerifier()

        resolved_audit_directory = audit_directory
        if report_root is not None:
            resolved_audit_directory = Path(report_root) / "remediation"
        self.audit = RemediationAudit(directory=resolved_audit_directory)

        self.requests: dict[
            str, RemediationRequest
        ] = {}
        self.status_callback = None
        self.executor.status_callback = self._notify_status

        self._pipeline_lock = asyncio.Lock()

    def _notify_status(self, request: RemediationRequest) -> None:
        if self.status_callback is not None:
            self.status_callback(request)

    @staticmethod
    def utc_now():
        return datetime.now(timezone.utc)

    def propose(
        self,
        incident: Incident,
    ) -> RemediationRequest | None:

        # Require a completed investigation before proposing.
        if incident.status != "investigated":
            return None

        if not incident.investigation_id:
            return None

        if not incident.investigation_report:
            return None

        # Avoid duplicate proposals for the same incident
        # within the current manager instance.
        for existing in self.requests.values():

            if existing.incident_id == incident.incident_id:
                return None

        rule = incident.signal.rule
        observed_value = incident.signal.observed_value

        if (
            rule == "service_unavailable"
            and observed_value in ("exited", "created")
        ):

            action = "start_service"

            reason = (
                f"{incident.service} is unavailable. "
                f"Observed container state: "
                f"{observed_value}. "
                "Starting the existing container "
                "may restore service availability."
            )

        else:

            # Restarts, injected-fault removal, and metric anomalies
            # remain manual actions. Only stopped-container starts are
            # proposed automatically.
            return None

        request = RemediationRequest(
            incident_id=incident.incident_id,
            investigation_id=incident.investigation_id,
            service=incident.service,
            action=action,
            reason=reason,
            severity=incident.severity,
        )

        decision = self.policy.evaluate(request)

        if not decision.allowed:

            print(
                f"REMEDIATION BLOCKED | "
                f"{incident.service} | "
                f"{decision.reason}",
                flush=True,
            )

            return None

        self.audit.record(
            "remediation_proposed",
            request,
            {
                "policy_reason": decision.reason,
                "proposed_command": decision.command,
            },
        )

        self.requests[
            request.remediation_id
        ] = request

        return request

    async def request_approval(
        self,
        request: RemediationRequest,
    ) -> RemediationRequest:

        if (
            self.requests.get(request.remediation_id)
            is not request
        ):
            raise ValueError(
                "Unknown remediation request."
            )

        if request.status != "pending_approval":
            raise ValueError(
                "Request is not awaiting approval."
            )

        decision = self.policy.evaluate(request)

        if not decision.allowed:
            raise ValueError(decision.reason)

        self.audit.record(
            "approval_requested",
            request,
        )

        # Terminal input runs outside the asyncio event loop.
        request = await asyncio.to_thread(
            self.approval.request_terminal_approval,
            request,
        )

        if request.status == "approved":

            self.audit.record(
                "remediation_approved",
                request,
            )

        elif request.status == "rejected":

            self.audit.record(
                "remediation_rejected",
                request,
                {
                    "reason": request.rejection_reason,
                },
            )

        return request

    async def execute_approved(
        self,
        request: RemediationRequest,
    ) -> RemediationRequest:

        async with self._pipeline_lock:

            if (
                self.requests.get(request.remediation_id)
                is not request
            ):
                raise ValueError(
                    "Unknown remediation request."
                )

            if request.status != "approved":

                print(
                    "Execution skipped: "
                    "request is not approved.",
                    flush=True,
                )

                return request

            # Persist the execution intent before any
            # infrastructure-changing operation.
            self.audit.record(
                "execution_requested",
                request,
            )

            try:

                execution_result = (
                    await self.executor.execute(request)
                )

            except Exception as exc:

                request.status = "failed"
                request.error = (
                    f"Execution error: "
                    f"{type(exc).__name__}"
                )

                request.completed_at = self.utc_now()

                self.audit.record(
                    "execution_error",
                    request,
                    {
                        "error": request.error,
                        "outcome_uncertain": True,
                    },
                )
                self._notify_status(request)

                return request

            if not execution_result.get("success"):

                request.execution_result = (
                    execution_result
                )

                if request.status != "expired":
                    request.status = "failed"

                request.error = (
                    execution_result.get("message")
                    or "Remediation execution failed."
                )

                request.completed_at = self.utc_now()

                self.audit.record(
                    "execution_failed",
                    request,
                    execution_result,
                )
                self._notify_status(request)

                return request

            self.audit.record(
                "execution_completed",
                request,
                execution_result,
            )

            # Verification must occur separately from
            # successful Docker command execution.
            self.audit.record(
                "verification_started",
                request,
            )

            try:

                verification_result = (
                    await self.verifier.verify(request)
                )

            except Exception as exc:

                verification_result = {
                    "success": False,
                    "message": (
                        f"Verification error: "
                        f"{type(exc).__name__}"
                    ),
                }

            request.verification_result = (
                verification_result
            )

            if verification_result.get("success"):

                request.status = "succeeded"
                request.error = None

                event = "remediation_succeeded"

            else:

                request.status = "verification_failed"

                request.error = (
                    verification_result.get("message")
                    or "Recovery verification failed."
                )

                event = "remediation_verification_failed"

            request.completed_at = self.utc_now()

            self.audit.record(
                event,
                request,
                verification_result,
            )
            self._notify_status(request)

            return request

    async def handle_incident(
        self,
        incident: Incident,
    ) -> RemediationRequest | None:

        request = self.propose(incident)

        if request is None:

            print(
                f"No automatic remediation proposal "
                f"for incident {incident.incident_id}.",
                flush=True,
            )

            return None

        request = await self.request_approval(request)

        if request.status != "approved":
            return request

        return await self.execute_approved(request)
