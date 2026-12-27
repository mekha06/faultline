"""Regression coverage for remediation approval and recovery safety."""

import asyncio
import hashlib
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api.runtime import Runtime
from app.config import settings
from app.schemas.incident import DetectionSignal, Incident
from app.schemas.remediation import RemediationRequest


def incident(status="investigated", **kwargs):
    signal = DetectionSignal(
        rule="service_unavailable", service="payment-service", severity="critical",
        source="test", description="container stopped", observed_value="exited",
    )
    return Incident(
        fingerprint=signal.fingerprint, service=signal.service, title=signal.description,
        severity="critical", status=status, signal=signal,
        investigation_id="test-investigation", investigation_report="reviewed",
        **kwargs,
    )


def request_for(item, status="pending_approval"):
    request = RemediationRequest(
        incident_id=item.incident_id, investigation_id=item.investigation_id,
        service=item.service, action="start_service", reason="restore service",
        severity=item.severity, status=status,
    )
    item.remediation_id = request.remediation_id
    return request


def report_snapshot(root: Path):
    if not root.exists():
        return {}
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in root.rglob("*") if path.is_file()
    }


def set_canonical(rt, item):
    rt.monitor.incident_history.append(item)
    rt.monitor.active_incidents[item.fingerprint] = item
    rt.monitor.remediation_enabled = True


def test_duplicate_and_resolved_incidents_conflict_without_mutation():
    async def run(root):
        rt = Runtime(root)
        canonical = incident()
        duplicate = incident()
        set_canonical(rt, canonical)
        rt.monitor.incident_history.append(duplicate)
        stale_request = request_for(duplicate)
        rt.monitor.remediation_manager.requests[stale_request.remediation_id] = stale_request
        try:
            await rt.decide(stale_request.remediation_id, "operator", True)
            raise AssertionError("duplicate incident approval was accepted")
        except RuntimeError as exc:
            assert "canonical active incident" in str(exc)
        assert stale_request.status == "pending_approval"

        resolved = incident(status="resolved")
        rt.monitor.incident_history.append(resolved)
        resolved_request = request_for(resolved)
        rt.monitor.remediation_manager.requests[resolved_request.remediation_id] = resolved_request
        try:
            await rt.decide(resolved_request.remediation_id, "operator", True)
            raise AssertionError("resolved incident approval was accepted")
        except RuntimeError as exc:
            assert "canonical active incident" in str(exc)
        await rt.close()

    with TemporaryDirectory() as directory:
        asyncio.run(run(Path(directory)))


def test_duplicate_approval_and_state_change_before_execution_are_blocked():
    async def run(root):
        rt = Runtime(root)
        item = incident()
        set_canonical(rt, item)
        remediation = request_for(item)
        manager = rt.monitor.remediation_manager
        manager.requests[remediation.remediation_id] = remediation
        manager.execute_approved = AsyncMock(return_value=remediation)

        approved = await rt.decide(remediation.remediation_id, "operator", True)
        assert approved.status == "approved"
        try:
            await rt.decide(remediation.remediation_id, "operator", True)
            raise AssertionError("duplicate approval was accepted")
        except RuntimeError as exc:
            assert "not awaiting" in str(exc)
        await rt.job_tasks[f"remediation:{remediation.remediation_id}"]
        await rt.close()

        rt = Runtime(root / "state-change")
        item = incident()
        set_canonical(rt, item)
        remediation = request_for(item)
        manager = rt.monitor.remediation_manager
        manager.requests[remediation.remediation_id] = remediation
        manager.execute_approved = AsyncMock(return_value=remediation)
        item.status = "resolved"
        await rt._execute_remediation(remediation)
        manager.execute_approved.assert_not_awaited()
        assert remediation.status == "failed"
        assert item.remediation_status == "failed"
        events = (root / "state-change" / "remediation" / "audit-events.jsonl").read_text(encoding="utf-8")
        assert "execution_blocked_after_approval" in events
        await rt.close()

    with TemporaryDirectory() as directory:
        asyncio.run(run(Path(directory)))


def test_executor_rechecks_canonical_incident_after_container_inspection():
    async def run(root):
        rt = Runtime(root)
        item = incident()
        set_canonical(rt, item)
        remediation = request_for(item)
        from app.remediation.approval import ApprovalManager
        ApprovalManager().approve(remediation, "operator")
        manager = rt.monitor.remediation_manager
        manager.requests[remediation.remediation_id] = remediation
        manager.executor.infrastructure.inspect_container = AsyncMock(side_effect=lambda _:
            (setattr(item, "status", "resolved") or {"status": "exited"}))
        manager.executor._run_command = Mock(side_effect=AssertionError("command must not execute"))
        result = await manager.execute_approved(remediation)
        assert remediation.execution_result and not remediation.execution_result["success"]
        assert remediation.status == "failed"
        assert item.remediation_status == "failed"
        manager.executor._run_command.assert_not_called()
        await rt.close()

    with TemporaryDirectory() as directory:
        asyncio.run(run(Path(directory)))


def test_interrupted_remediation_is_failed_and_never_replayed():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        original = incident()
        remediation = request_for(original, status="executing")
        original.remediation_id = remediation.remediation_id
        original.remediation_status = "executing"
        (root / "incidents").mkdir()
        (root / "remediation").mkdir()
        (root / "incidents" / f"{original.incident_id}.json").write_text(original.model_dump_json(), encoding="utf-8")
        (root / "remediation" / f"{remediation.remediation_id}.json").write_text(remediation.model_dump_json(), encoding="utf-8")
        rt = Runtime(root)
        recovered = rt.monitor.remediation_manager.requests[remediation.remediation_id]
        linked = next(i for i in rt.monitor.incident_history if i.incident_id == original.incident_id)
        assert recovered.status == linked.remediation_status == "failed"
        assert not rt.job_tasks
        events = (root / "remediation" / "audit-events.jsonl").read_text(encoding="utf-8")
        assert "restart_interrupted_remediation" in events
        asyncio.run(rt.close())


def test_unexpected_executor_failure_is_audited_and_status_synced():
    async def run(root):
        rt = Runtime(root)
        item = incident()
        set_canonical(rt, item)
        remediation = request_for(item)
        from app.remediation.approval import ApprovalManager
        ApprovalManager().approve(remediation, "operator")
        manager = rt.monitor.remediation_manager
        manager.requests[remediation.remediation_id] = remediation
        manager.executor.execute = AsyncMock(side_effect=RuntimeError("secret detail"))
        result = await manager.execute_approved(remediation)
        assert result.status == "failed"
        assert item.remediation_status == "failed"
        events = (root / "remediation" / "audit-events.jsonl").read_text(encoding="utf-8")
        assert '"event": "execution_error"' in events
        assert "secret detail" not in events
        await rt.close()

    with TemporaryDirectory() as directory:
        asyncio.run(run(Path(directory)))


def test_lifecycle_transitions_sync_linked_incident():
    async def run(root):
        rt = Runtime(root)
        item = incident()
        set_canonical(rt, item)
        remediation = request_for(item)
        manager = rt.monitor.remediation_manager
        manager.requests[remediation.remediation_id] = remediation
        manager.approval.approve(remediation, "operator")
        rt._sync_remediation_status(remediation)
        observed = [item.remediation_status]

        original_callback = rt._sync_remediation_status

        def capture(request):
            original_callback(request)
            observed.append(item.remediation_status)

        manager.status_callback = capture

        async def execute(request):
            request.status = "executing"
            manager._notify_status(request)
            request.status = "verifying"
            manager._notify_status(request)
            return {"success": True, "return_code": 0}

        manager.executor.execute = AsyncMock(side_effect=execute)
        manager.verifier.verify = AsyncMock(return_value={"success": True, "message": "healthy"})
        await manager.execute_approved(remediation)
        assert observed == ["approved", "executing", "verifying", "succeeded"]
        assert item.remediation_status == remediation.status == "succeeded"
        await rt.close()

    with TemporaryDirectory() as directory:
        asyncio.run(run(Path(directory)))


if __name__ == "__main__":
    real_reports = Path(settings.reports_directory)
    before = report_snapshot(real_reports)
    for test in [
        test_duplicate_and_resolved_incidents_conflict_without_mutation,
        test_duplicate_approval_and_state_change_before_execution_are_blocked,
        test_executor_rechecks_canonical_incident_after_container_inspection,
        test_interrupted_remediation_is_failed_and_never_replayed,
        test_unexpected_executor_failure_is_audited_and_status_synced,
        test_lifecycle_transitions_sync_linked_incident,
    ]:
        test()
    assert before == report_snapshot(real_reports), "Tests modified genuine runtime reports."
    print("Remediation safety regressions passed.")
