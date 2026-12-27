
import hashlib
import json
import shlex

from datetime import datetime, timezone

from app.schemas.remediation import RemediationRequest
from app.remediation.policy import RemediationPolicy


def utc_now():
    return datetime.now(timezone.utc)


def calculate_approval_fingerprint(
    request: RemediationRequest,
) -> str:

    payload = {
        "remediation_id": request.remediation_id,
        "incident_id": request.incident_id,
        "investigation_id": request.investigation_id,
        "service": request.service,
        "action": request.action,
        "reason": request.reason,
        "severity": request.severity,
        "created_at": request.created_at.isoformat(),
        "approved_by": request.approved_by,
        "approved_at": (
            request.approved_at.isoformat()
            if request.approved_at
            else None
        ),
    }

    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


class ApprovalManager:

    def __init__(self):
        self.policy = RemediationPolicy()

    def approve(
        self,
        request: RemediationRequest,
        operator: str,
    ) -> RemediationRequest:

        if request.status != "pending_approval":
            raise ValueError(
                "Only pending requests can be approved."
            )

        operator = operator.strip()

        if not operator:
            raise ValueError(
                "Operator identity is required."
            )

        decision = self.policy.evaluate(request)

        if not decision.allowed:
            raise ValueError(decision.reason)

        request.approved_by = operator
        request.approved_at = utc_now()

        request.approval_fingerprint = (
            calculate_approval_fingerprint(request)
        )

        request.status = "approved"

        return request

    def reject(
        self,
        request: RemediationRequest,
        operator: str,
        reason: str,
    ) -> RemediationRequest:

        if request.status != "pending_approval":
            raise ValueError(
                "Only pending requests can be rejected."
            )

        operator = operator.strip()
        reason = reason.strip()

        if not operator:
            raise ValueError(
                "Operator identity is required."
            )

        if not reason:
            raise ValueError(
                "Rejection reason is required."
            )

        request.status = "rejected"
        request.rejected_by = operator
        request.rejected_at = utc_now()
        request.rejection_reason = reason
        request.completed_at = utc_now()

        return request

    def request_terminal_approval(
        self,
        request: RemediationRequest,
    ) -> RemediationRequest:

        if request.status != "pending_approval":
            raise ValueError(
                "Request is not pending approval."
            )

        decision = self.policy.evaluate(request)

        if not decision.allowed or not decision.command:
            raise ValueError(decision.reason)

        print("\n" + "=" * 60)
        print("NETSENTINEL REMEDIATION APPROVAL")
        print("=" * 60)

        print(
            f"Request ID : {request.remediation_id}"
        )
        print(
            f"Incident ID: {request.incident_id}"
        )
        print(f"Service    : {request.service}")
        print(f"Action     : {request.action}")
        print(f"Severity   : {request.severity}")
        print(f"Reason     : {request.reason!r}")

        print("\nProposed command:")
        print(shlex.join(decision.command))

        print(
            "\nWarning: This action changes "
            "the infrastructure state."
        )

        if request.action == "restart_service":
            print(
                "Restarting may temporarily "
                "interrupt active requests."
            )

        try:
            operator = input(
                "\nEnter operator name: "
            ).strip()

            if not operator:
                raise ValueError(
                    "Operator identity is required."
                )

            response = input(
                "Type APPROVE to execute, "
                "or anything else to reject: "
            ).strip()

            if response == "APPROVE":

                self.approve(request, operator)

                print("\nRemediation approved.")

            else:

                reason = input(
                    "Rejection reason: "
                ).strip()

                self.reject(
                    request,
                    operator,
                    reason or "Operator declined approval.",
                )

                print("\nRemediation rejected.")

        except (KeyboardInterrupt, EOFError):

            print("\nApproval cancelled.")

            self.reject(
                request,
                "terminal-session",
                "Approval cancelled or interrupted.",
            )

        return request
