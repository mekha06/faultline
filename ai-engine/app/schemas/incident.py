
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


class DetectionSignal(BaseModel):

    rule: str

    service: str

    severity: Literal[
        "critical",
        "high",
        "medium",
        "low",
    ]

    source: str

    description: str

    observed_value: Any = None

    threshold: Any = None

    detected_at: datetime = Field(
        default_factory=lambda: datetime.now(
            timezone.utc
        )
    )

    @property
    def fingerprint(self) -> str:

        return f"{self.rule}:{self.service}"


class Incident(BaseModel):

    incident_id: str = Field(
        default_factory=lambda: str(uuid4())
    )

    fingerprint: str

    service: str

    title: str

    severity: str

    status: Literal[
        "detected",
        "investigating",
        "investigated",
        "investigation_failed",
        "resolved",
    ] = "detected"

    detected_at: datetime = Field(
        default_factory=lambda: datetime.now(
            timezone.utc
        )
    )

    resolved_at: datetime | None = None

    signal: DetectionSignal

    investigation_id: str | None = None

    investigation_report: str | None = None

    investigation_status: str | None = None
