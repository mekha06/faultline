
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


RemediationAction = Literal[
    "start_service",
    "restart_service",
    "clear_injected_fault",
]

RemediationStatus = Literal[
    "pending_approval",
    "approved",
    "rejected",
    "executing",
    "verifying",
    "succeeded",
    "failed",
    "verification_failed",
    "expired",
]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RemediationRequest(BaseModel):
    remediation_id: str = Field(
        default_factory=lambda: str(uuid4())
    )

    incident_id: str
    investigation_id: str | None = None

    service: str
    action: RemediationAction
    reason: str

    severity: Literal[
        "critical", "high", "medium", "low"
    ]

    status: RemediationStatus = "pending_approval"

    created_at: datetime = Field(
        default_factory=utc_now
    )

    approved_by: str | None = None
    approved_at: datetime | None = None
    approval_fingerprint: str | None = None

    rejected_by: str | None = None
    rejected_at: datetime | None = None
    rejection_reason: str | None = None

    execution_started_at: datetime | None = None
    execution_completed_at: datetime | None = None

    execution_result: dict | None = None
    verification_result: dict | None = None

    completed_at: datetime | None = None
    error: str | None = None


class PolicyDecision(BaseModel):
    allowed: bool
    reason: str
    command: list[str] | None = None
    requires_approval: bool = True
