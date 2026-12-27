
from app.schemas.remediation import (
    PolicyDecision,
    RemediationRequest,
)


PROJECT_NAME = "netsentinel"

ALLOWED_SERVICES = frozenset({
    "api-gateway",
    "user-service",
    "product-service",
    "order-service",
    "payment-service",
})

ALLOWED_ACTIONS = frozenset({
    "start_service",
    "restart_service",
    "clear_injected_fault",
})

FAULT_INJECTION_SERVICES = frozenset({
    "payment-service",
})


class RemediationPolicy:

    def evaluate(
        self,
        request: RemediationRequest,
    ) -> PolicyDecision:

        if request.service not in ALLOWED_SERVICES:
            return PolicyDecision(
                allowed=False,
                reason=(
                    f"Service '{request.service}' "
                    "is not approved for remediation."
                ),
            )

        if request.action not in ALLOWED_ACTIONS:
            return PolicyDecision(
                allowed=False,
                reason="Remediation action is not permitted.",
            )

        if not request.reason.strip():
            return PolicyDecision(
                allowed=False,
                reason="A remediation reason is required.",
            )

        base_command = [
            "docker",
            "compose",
            "-p",
            PROJECT_NAME,
        ]

        if request.action == "start_service":
            command = base_command + [
                "start",
                request.service,
            ]

        elif request.action == "restart_service":
            command = base_command + [
                "restart",
                request.service,
            ]

        elif request.action == "clear_injected_fault":

            if request.service not in FAULT_INJECTION_SERVICES:
                return PolicyDecision(
                    allowed=False,
                    reason=(
                        "Fault removal is not permitted "
                        "for this service."
                    ),
                )

            command = base_command + [
                "exec",
                "-T",
                request.service,
                "rm",
                "-f",
                "/tmp/netsentinel-fault.json",
            ]

        else:
            return PolicyDecision(
                allowed=False,
                reason="Unsupported remediation action.",
            )

        return PolicyDecision(
            allowed=True,
            reason=(
                "Action satisfies the remediation policy. "
                "Human approval is required."
            ),
            command=command,
            requires_approval=True,
        )
