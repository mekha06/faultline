from __future__ import annotations

import asyncio
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from app.detection.monitor import IncidentMonitor
from app.config import settings
from app.schemas.incident import Incident
from app.schemas.remediation import RemediationRequest


APPROVAL_VALIDITY = timedelta(minutes=10)
INVESTIGATION_STATUSES = {
    "pending",
    "queued",
    "running",
    "investigating",
    "completed",
    "budget_exhausted",
    "insufficient_evidence",
    "failed",
    "investigation_failed",
}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def json_safe(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items() if key != "messages"}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def atomic_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(json_safe(data), indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def normalize_investigation_report(value: Any) -> dict[str, Any] | None:
    """Validate stored investigation records and expose stable API field names."""
    if not isinstance(value, dict):
        return None
    try:
        investigation_id = str(UUID(str(value.get("investigation_id", ""))))
    except (ValueError, TypeError, AttributeError):
        return None

    status = value.get("status")
    query = value.get("query")
    evidence = value.get("evidence")
    if (
        not isinstance(status, str)
        or status not in INVESTIGATION_STATUSES
        or not isinstance(query, str)
        or not query.strip()
    ):
        return None
    if not isinstance(evidence, list):
        return None

    report = value.get("report")
    if report is None:
        report = value.get("final_report")
    if report is not None and not isinstance(report, str):
        return None
    if report is None:
        is_active = status in {"pending", "queued", "running", "investigating"}
        has_failure = status == "failed" and isinstance(value.get("error"), str) and bool(value["error"].strip())
        if not is_active and not has_failure:
            return None

    def valid_timestamp(candidate: Any) -> str | None:
        if isinstance(candidate, datetime):
            return candidate.isoformat()
        if not isinstance(candidate, str):
            return None
        try:
            return datetime.fromisoformat(candidate.replace("Z", "+00:00")).isoformat()
        except ValueError:
            return None

    created_at = valid_timestamp(value.get("created_at"))
    if created_at is None:
        created_at = valid_timestamp(value.get("started_at"))
    if created_at is None:
        return None

    completed_at_value = value.get("completed_at")
    if completed_at_value is not None and valid_timestamp(completed_at_value) is None:
        return None

    return {
        **value,
        "investigation_id": investigation_id,
        "status": status,
        "query": query,
        "evidence": evidence,
        "report": report,
        "created_at": created_at,
    }


class Runtime:
    """Process-local orchestration. Run exactly one Uvicorn worker."""

    def __init__(self, report_root: Path | str | None = None) -> None:
        self.report_root = Path(report_root or settings.reports_directory).resolve()
        remediation_default = os.getenv(
            "NETSENTINEL_REMEDIATION_ENABLED",
            "true" if settings.netsentinel_remediation_enabled else "false",
        ).lower() == "true"
        self.monitor = IncidentMonitor(
            report_directory=self.report_root,
            remediation_enabled=remediation_default,
        )
        self.monitor.api_mode = True
        self.monitor.remediation_enabled = remediation_default
        if self.monitor.remediation_manager is None:
            from app.remediation.manager import RemediationManager
            self.monitor.remediation_manager = RemediationManager(
                report_root=self.report_root
            )
        self.monitor_running = False
        self.monitor_task: asyncio.Task | None = None
        self.jobs: dict[str, dict[str, Any]] = {}
        self.job_tasks: dict[str, asyncio.Task] = {}
        self.lock = asyncio.Lock()
        self.decision_lock = asyncio.Lock()
        self.recovery_warnings: list[dict[str, Any]] = []
        self.shutdown = False
        self._load_incidents()
        self._load_remediations()
        self._recover_investigation_jobs()
        self._configure_remediation_manager()

    def _configure_remediation_manager(self) -> None:
        manager = self.monitor.remediation_manager
        if manager is None:
            return
        manager.status_callback = self._sync_remediation_status
        manager.executor.execution_guard = self._is_current_remediation

    def _incident_for_remediation(self, request: RemediationRequest) -> Incident | None:
        return next(
            (item for item in self.monitor.incident_history if item.incident_id == request.incident_id),
            None,
        )

    def _is_current_remediation(self, request: RemediationRequest) -> bool:
        incident = self._incident_for_remediation(request)
        return bool(
            self.monitor.remediation_enabled
            and incident is not None
            and incident.status == "investigated"
            and incident.remediation_id == request.remediation_id
            and self.monitor.active_incidents.get(incident.fingerprint) is incident
        )

    def _sync_remediation_status(self, request: RemediationRequest) -> None:
        incident = self._incident_for_remediation(request)
        if incident is None:
            return
        incident.remediation_status = request.status
        incident.remediation_error = request.error
        self.save_incident(incident)
        self.save_remediation(request)

    def _load_incidents(self) -> None:
        directory = self.report_root / "incidents"
        if not directory.exists():
            return
        loaded: list[Incident] = []
        for path in sorted(directory.glob("*.json"), key=lambda item: item.name):
            if path.name.endswith("-investigation.json"):
                continue
            try:
                incident = Incident.model_validate_json(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            loaded.append(incident)
        loaded.sort(key=lambda item: (item.detected_at, item.incident_id))
        self.monitor.incident_history.extend(loaded)
        active_by_fingerprint: dict[str, list[Incident]] = {}
        for incident in loaded:
            if incident.status != "resolved":
                active_by_fingerprint.setdefault(incident.fingerprint, []).append(incident)
        for fingerprint, incidents in sorted(active_by_fingerprint.items()):
            # Keep all history, but select the earliest unresolved record deterministically.
            self.monitor.active_incidents[fingerprint] = incidents[0]
            if len(incidents) > 1:
                warning = {
                    "code": "duplicate_active_fingerprint",
                    "fingerprint": fingerprint,
                    "selected_incident_id": incidents[0].incident_id,
                    "other_incident_ids": [item.incident_id for item in incidents[1:]],
                    "message": "Multiple unresolved incident records share a fingerprint. Manual review is required.",
                }
                self.recovery_warnings.append(warning)

    def _load_remediations(self) -> None:
        directory = self.report_root / "remediation"
        manager = self.monitor.remediation_manager
        if not directory.exists():
            return
        incident_by_id = {item.incident_id: item for item in self.monitor.incident_history}
        for path in directory.glob("*.json"):
            if path.name == "audit-events.jsonl":
                continue
            try:
                request = RemediationRequest.model_validate_json(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            incident = incident_by_id.get(request.incident_id)
            if request.status in {"approved", "executing", "verifying"}:
                previous_status = request.status
                request.status = "failed"
                request.error = "Service restarted before execution completed. Manual review required."
                request.completed_at = utc_now()
                manager.audit.record(
                    "restart_interrupted_remediation",
                    request,
                    {"previous_state": previous_status, "action_taken": "marked_failed_no_replay"},
                )
                if incident:
                    incident.remediation_status = request.status
                    incident.remediation_error = request.error
                    self.save_incident(incident)
            elif request.status == "pending_approval" and utc_now() - request.created_at > APPROVAL_VALIDITY:
                request.status = "expired"
                request.error = "Pending approval expired during service restart. A new investigation and proposal are required."
                request.completed_at = utc_now()
                manager.audit.record(
                    "restart_expired_pending_approval",
                    request,
                    {"action_taken": "expired_without_execution"},
                )
                if incident:
                    incident.remediation_status = request.status
                    incident.remediation_error = request.error
                    self.save_incident(incident)
            manager.requests[request.remediation_id] = request

    def save_incident(self, incident: Incident) -> None:
        atomic_json(self.report_root / "incidents" / f"{incident.incident_id}.json", incident)

    def save_remediation(self, request: RemediationRequest) -> None:
        atomic_json(self.report_root / "remediation" / f"{request.remediation_id}.json", request)

    def save_job(self, job: dict[str, Any]) -> None:
        atomic_json(self.report_root / "investigations" / f"{job['investigation_id']}.json", job)

    def _recover_investigation_jobs(self) -> None:
        directory = self.report_root / "investigations"
        if not directory.exists():
            return
        for path in sorted(directory.glob("*.json"), key=lambda item: item.name):
            try:
                job = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                continue
            if not isinstance(job, dict):
                continue
            if isinstance(job.get("status"), str) and job["status"] in {"queued", "running"}:
                job["status"] = "failed"
                job["error"] = "Investigation was interrupted by service restart."
                job["completed_at"] = utc_now().isoformat()
                self.save_job(job)
            investigation_id = job.get("investigation_id")
            if isinstance(investigation_id, str) and investigation_id:
                self.jobs[investigation_id] = job

    async def start_monitor(self, remediation_enabled: bool | None = None) -> dict[str, Any]:
        async with self.lock:
            if remediation_enabled is not None:
                if self.monitor_running:
                    raise RuntimeError("Stop monitoring before changing remediation mode.")
                self.monitor.remediation_enabled = remediation_enabled
                if remediation_enabled and self.monitor.remediation_manager is None:
                    from app.remediation.manager import RemediationManager
                    self.monitor.remediation_manager = RemediationManager(
                        report_root=self.report_root
                    )
                    self._configure_remediation_manager()
            if not self.monitor_running:
                self.shutdown = False
                self.monitor_running = True
                self.monitor_task = asyncio.create_task(self._monitor_loop())
            return self.monitor_status()

    async def stop_monitor(self) -> dict[str, Any]:
        async with self.lock:
            task = self.monitor_task
            self.monitor_running = False
            if task:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                finally:
                    if self.monitor_task is task:
                        self.monitor_task = None
        return self.monitor_status()

    async def _monitor_loop(self) -> None:
        while self.monitor_running:
            try:
                await self.monitor.scan_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.monitor.last_error = type(exc).__name__
            interval = int(os.getenv("MONITOR_INTERVAL_SECONDS", str(settings.monitor_interval_seconds)))
            await asyncio.sleep(max(1, interval))

    def monitor_status(self) -> dict[str, Any]:
        return {
            "running": self.monitor_running,
            "cycle": self.monitor.cycle,
            "active_incidents": len(self.monitor.active_incidents),
            "anomalies": self.monitor.current_anomalies,
            "last_scan": getattr(self.monitor, "last_scan_at", None),
            "last_error": getattr(self.monitor, "last_error", None),
            "remediation_enabled": self.monitor.remediation_enabled,
            "recovery_warnings": list(self.recovery_warnings),
        }

    async def create_investigation(self, query: str) -> dict[str, Any]:
        from app.workflows.investigation import investigate

        query = query.strip()
        if not query:
            raise ValueError("Investigation query cannot be blank.")
        investigation_id = str(uuid.uuid4())
        job = {
            "investigation_id": investigation_id,
            "status": "queued",
            "query": query,
            "created_at": utc_now().isoformat(),
            "started_at": None,
            "completed_at": None,
            "evidence": [],
            "report": None,
            "error": None,
        }
        self.jobs[investigation_id] = job
        self.save_job(job)

        async def run_job() -> None:
            job["status"] = "running"
            job["started_at"] = utc_now().isoformat()
            self.save_job(job)
            try:
                result = await asyncio.wait_for(investigate(query), timeout=180)
                data = json_safe(result)
                job.update({
                    "status": data.get("status", "completed"),
                    "started_at": data.get("started_at") or job["started_at"],
                    "completed_at": data.get("completed_at") or utc_now().isoformat(),
                    "evidence": data.get("evidence", []),
                    "report": data.get("final_report", ""),
                    "model_rounds": data.get("model_rounds"),
                    "tool_calls": data.get("tool_calls"),
                    "termination_reason": data.get("termination_reason"),
                })
            except asyncio.TimeoutError:
                job.update({"status": "failed", "error": "Investigation timed out.", "completed_at": utc_now().isoformat()})
            except Exception as exc:
                job.update({"status": "failed", "error": type(exc).__name__, "completed_at": utc_now().isoformat()})
            finally:
                self.save_job(job)

        task = asyncio.create_task(run_job())
        self.job_tasks[investigation_id] = task
        task.add_done_callback(lambda _: self.job_tasks.pop(investigation_id, None))
        return {"investigation_id": investigation_id, "status": "queued"}

    def load_investigation_reports(self) -> list[dict[str, Any]]:
        """Load valid jobs and historical reports from the three supported locations."""
        reports_by_id: dict[str, dict[str, Any]] = {}

        # A current process view takes precedence over any persisted snapshot.
        for value in self.jobs.values():
            normalized = normalize_investigation_report(value)
            if normalized:
                reports_by_id[normalized["investigation_id"]] = normalized

        candidates = [
            *sorted((self.report_root / "investigations").glob("*.json")),
            *sorted((self.report_root / "incidents").glob("*-investigation.json")),
            *sorted(self.report_root.glob("*.json")),
        ]
        for path in candidates:
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                continue
            normalized = normalize_investigation_report(value)
            if normalized is None:
                continue
            reports_by_id.setdefault(normalized["investigation_id"], normalized)

        def sort_timestamp(report: dict[str, Any]) -> datetime:
            try:
                parsed = datetime.fromisoformat(report["created_at"].replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    return parsed.replace(tzinfo=timezone.utc)
                return parsed
            except (TypeError, ValueError):
                return datetime.min.replace(tzinfo=timezone.utc)

        return sorted(
            reports_by_id.values(),
            key=lambda report: (sort_timestamp(report), report["investigation_id"]),
            reverse=True,
        )

    def get_job(self, investigation_id: str) -> dict[str, Any] | None:
        try:
            normalized_id = str(UUID(investigation_id))
        except (ValueError, TypeError, AttributeError):
            return None
        return next(
            (item for item in self.load_investigation_reports() if item["investigation_id"] == normalized_id),
            None,
        )

    async def decide(self, remediation_id: str, operator: str, approve: bool, reason: str | None = None) -> RemediationRequest:
        if not self.monitor.remediation_enabled or not self.monitor.remediation_manager:
            raise PermissionError("Remediation is disabled.")
        async with self.decision_lock:
            manager = self.monitor.remediation_manager
            request = manager.requests.get(remediation_id)
            if request is None:
                raise KeyError("Remediation not found.")
            incident = next((item for item in self.monitor.incident_history if item.incident_id == request.incident_id), None)
            if incident is None or not self._is_current_remediation(request):
                raise RuntimeError("Incident is duplicate, resolved, stale, or no longer the canonical active incident.")
            if request.status != "pending_approval":
                raise RuntimeError("Remediation is not awaiting an operator decision.")
            if utc_now() - request.created_at > APPROVAL_VALIDITY:
                request.status = "expired"
                request.error = "Pending approval expired. A new investigation and proposal are required."
                request.completed_at = utc_now()
                manager.audit.record("pending_approval_expired", request, {"action_taken": "expired_without_execution"})
                incident.remediation_status = request.status
                incident.remediation_error = request.error
                self.save_incident(incident)
                raise RuntimeError("Remediation approval expired and requires a fresh proposal.")
            if approve:
                manager.approval.approve(request, operator)
            else:
                manager.approval.reject(request, operator, reason or "Rejected by operator.")
            manager.audit.record("remediation_approved" if approve else "remediation_rejected", request, {"reason": reason} if reason else None)
            self._sync_remediation_status(request)
            if approve:
                task = asyncio.create_task(self._execute_remediation(request))
                self.job_tasks[f"remediation:{remediation_id}"] = task
                task.add_done_callback(lambda _: self.job_tasks.pop(f"remediation:{remediation_id}", None))
            else:
                self.save_remediation(request)
                incident.remediation_status = request.status
                self.save_incident(incident)
            return request

    async def _execute_remediation(self, request: RemediationRequest) -> None:
        incident = next((item for item in self.monitor.incident_history if item.incident_id == request.incident_id), None)
        try:
            if not self._is_current_remediation(request):
                request.status = "failed"
                request.error = "Incident eligibility changed after approval. No command was executed."
                request.completed_at = utc_now()
                self.monitor.remediation_manager.audit.record(
                    "execution_blocked_after_approval",
                    request,
                    {"action_taken": "no_execution", "incident_status": incident.status if incident else "missing"},
                )
                self.monitor.remediation_manager._notify_status(request)
                return
            request.status = "approved"
            self._sync_remediation_status(request)
            await self.monitor.remediation_manager.execute_approved(request)
        except Exception as exc:
            request.status = "failed"
            request.error = f"Execution failed: {type(exc).__name__}"
            request.completed_at = utc_now()
            try:
                self.monitor.remediation_manager.audit.record(
                    "execution_pipeline_error",
                    request,
                    {"error_type": type(exc).__name__, "action_taken": "failed_no_replay"},
                )
            except Exception:
                pass
        finally:
            self._sync_remediation_status(request)

    async def close(self) -> None:
        await self.stop_monitor()
        self.shutdown = True
        # Do not silently abandon an in-flight Docker action or verification.
        if self.job_tasks:
            await asyncio.gather(*list(self.job_tasks.values()), return_exceptions=True)
        if self.monitor._incident_tasks:
            await asyncio.gather(*list(self.monitor._incident_tasks), return_exceptions=True)


def parse_uuid(value: str) -> str:
    return str(UUID(value))
