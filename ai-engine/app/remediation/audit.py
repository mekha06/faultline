
import json

from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from app.schemas.remediation import RemediationRequest


REPORT_DIRECTORY = (
    Path(__file__).resolve().parents[2]
    / "reports"
    / "remediation"
)


class RemediationAudit:

    def __init__(self, directory=None):

        self.directory = (
            Path(directory)
            if directory is not None
            else REPORT_DIRECTORY
        )

        self.directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.event_file = (
            self.directory / "audit-events.jsonl"
        )

    @staticmethod
    def utc_now():
        return datetime.now(timezone.utc)

    def save_request(
        self,
        request: RemediationRequest,
    ) -> Path:

        # Validate ID before using it as a filename.
        safe_id = str(UUID(request.remediation_id))

        destination = (
            self.directory / f"{safe_id}.json"
        )

        temporary = destination.with_suffix(".tmp")

        temporary.write_text(
            request.model_dump_json(indent=2),
            encoding="utf-8",
        )

        temporary.replace(destination)

        return destination

    def record_event(
        self,
        event: str,
        request: RemediationRequest,
        details: dict | None = None,
    ):

        record = {
            "timestamp": self.utc_now().isoformat(),
            "event": event,
            "remediation_id": request.remediation_id,
            "incident_id": request.incident_id,
            "investigation_id": request.investigation_id,
            "service": request.service,
            "action": request.action,
            "status": request.status,
            "approved_by": request.approved_by,
            "details": details or {},
        }

        with self.event_file.open(
            "a",
            encoding="utf-8",
        ) as file:

            file.write(
                json.dumps(
                    record,
                    ensure_ascii=False,
                    default=str,
                )
                + "\n"
            )

        print(
            f"AUDIT | {event} | "
            f"{request.remediation_id} | "
            f"{request.status}",
            flush=True,
        )

    def record(
        self,
        event: str,
        request: RemediationRequest,
        details: dict | None = None,
    ):

        self.save_request(request)

        self.record_event(
            event,
            request,
            details,
        )
