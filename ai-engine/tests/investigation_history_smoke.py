import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import create_app


REAL_REPORTS = Path(__file__).resolve().parents[1] / "reports"


def snapshot_report_tree(root: Path) -> dict[str, str]:
    if not root.exists():
        return {}
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(item for item in root.rglob("*") if item.is_file())
    }


def write_report(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def investigation_report(
    investigation_id: str,
    *,
    timestamp: str,
    report: str,
    status: str = "completed",
    evidence: list | None = None,
    include_created_at: bool = False,
) -> dict:
    value = {
        "investigation_id": investigation_id,
        "query": f"Investigate {investigation_id}",
        "status": status,
        "evidence": evidence if evidence is not None else [{"evidence_id": "E001", "result": "preserved"}],
        "final_report": report,
        "started_at": timestamp,
        "completed_at": timestamp,
        "model_rounds": 2,
        "tool_calls": 1,
        "termination_reason": "test fixture",
    }
    if include_created_at:
        value["created_at"] = timestamp
        value["report"] = report
    return value


def run_history_regression() -> None:
    before = snapshot_report_tree(REAL_REPORTS)
    with TemporaryDirectory(prefix="netsentinel-investigation-history-") as temp:
        root = Path(temp) / "reports"
        standalone_id = str(uuid4())
        linked_id = str(uuid4())
        saved_job_id = str(uuid4())
        duplicate_id = str(uuid4())
        memory_only_id = str(uuid4())
        snapshot_id = str(uuid4())
        remediation_id = str(uuid4())

        write_report(root / f"{standalone_id}.json", investigation_report(
            standalone_id, timestamp="2023-02-03T04:05:06+00:00", report="Legacy standalone report",
            evidence=[{"id": "legacy evidence", "value": 17}],
        ))
        linked = investigation_report(
            linked_id, timestamp="2024-03-04T05:06:07+00:00", report="Incident-linked report",
            status="budget_exhausted",
        )
        linked.pop("created_at", None)
        write_report(root / "incidents" / f"{linked_id}-investigation.json", linked)

        saved_job = investigation_report(
            saved_job_id, timestamp="2025-04-05T06:07:08+00:00", report="Persisted job report",
            include_created_at=True,
        )
        write_report(root / "investigations" / f"{saved_job_id}.json", saved_job)

        write_report(root / f"{duplicate_id}.json", investigation_report(
            duplicate_id, timestamp="2020-01-01T00:00:00+00:00", report="Old duplicate",
        ))
        write_report(root / "incidents" / f"{duplicate_id}-investigation.json", investigation_report(
            duplicate_id, timestamp="2021-01-01T00:00:00+00:00", report="Incident duplicate",
        ))
        write_report(root / "investigations" / f"{duplicate_id}.json", investigation_report(
            duplicate_id, timestamp="2022-01-01T00:00:00+00:00", report="Persisted duplicate",
            include_created_at=True,
        ))

        # A well-shaped incident snapshot is still excluded by its storage location and filename.
        write_report(root / "incidents" / f"{snapshot_id}.json", investigation_report(
            snapshot_id, timestamp="2026-01-01T00:00:00+00:00", report="Incident snapshot must be excluded",
        ))
        write_report(root / "remediation" / f"{remediation_id}.json", investigation_report(
            remediation_id, timestamp="2026-02-01T00:00:00+00:00", report="Remediation must be excluded",
        ))
        write_report(root / "reports-quarantine" / f"{uuid4()}.json", investigation_report(
            str(uuid4()), timestamp="2026-03-01T00:00:00+00:00", report="Quarantine must be excluded",
        ))

        malformed_paths = [
            root / "malformed.json",
            root / "investigations" / "wrong-evidence.json",
            root / "investigations" / "missing-query.json",
            root / "incidents" / f"{uuid4()}-investigation.json",
        ]
        malformed_paths[0].parent.mkdir(parents=True, exist_ok=True)
        malformed_paths[0].write_text("{not-json", encoding="utf-8")
        invalid_evidence = investigation_report(str(uuid4()), timestamp="2024-01-01T00:00:00Z", report="bad")
        invalid_evidence["evidence"] = {"not": "a list"}
        write_report(malformed_paths[1], invalid_evidence)
        missing_query = investigation_report(str(uuid4()), timestamp="2024-01-01T00:00:00Z", report="bad")
        missing_query.pop("query")
        write_report(malformed_paths[2], missing_query)
        invalid_timestamp = investigation_report(str(uuid4()), timestamp="not-a-date", report="bad")
        write_report(malformed_paths[3], invalid_timestamp)
        invalid_status_id = str(uuid4())
        invalid_status = investigation_report(invalid_status_id, timestamp="2024-01-01T00:00:00Z", report="bad")
        invalid_status["status"] = ["completed"]
        write_report(root / "investigations" / "invalid-status.json", invalid_status)
        write_report(root / "investigations" / "not-an-object.json", ["invalid", "shape"])

        with patch.dict(os.environ, {"NETSENTINEL_REMEDIATION_ENABLED": "false"}):
            with TestClient(create_app(root)) as client:
                runtime = client.app.state.runtime
                runtime.jobs[memory_only_id] = investigation_report(
                    memory_only_id, timestamp="2027-01-01T00:00:00+00:00", report="Active in-memory report",
                    status="running", evidence=[],
                )
                runtime.jobs[duplicate_id] = investigation_report(
                    duplicate_id, timestamp="2026-12-01T00:00:00+00:00", report="In-memory duplicate wins",
                    include_created_at=True,
                )
                runtime.jobs["malformed-memory-key"] = {"investigation_id": "broken"}

                response = client.get("/internal/investigations")
                assert response.status_code == 200, response.text
                reports = response.json()["investigations"]
                report_by_id = {item["investigation_id"]: item for item in reports}
                assert set(report_by_id) == {standalone_id, linked_id, saved_job_id, duplicate_id, memory_only_id}
                assert len(reports) == 5
                assert reports[0]["investigation_id"] == memory_only_id
                assert reports[1]["investigation_id"] == duplicate_id
                assert report_by_id[duplicate_id]["report"] == "In-memory duplicate wins"
                assert report_by_id[standalone_id]["report"] == "Legacy standalone report"
                assert report_by_id[standalone_id]["evidence"] == [{"id": "legacy evidence", "value": 17}]
                assert report_by_id[linked_id]["status"] == "budget_exhausted"
                assert report_by_id[linked_id]["report"] == "Incident-linked report"
                assert report_by_id[linked_id]["created_at"] == linked["started_at"]
                assert report_by_id[linked_id]["completed_at"] == linked["completed_at"]
                assert report_by_id[linked_id]["evidence"] == linked["evidence"]
                assert report_by_id[saved_job_id]["created_at"] == saved_job["created_at"]

                limited = client.get("/internal/investigations", params={"limit": 2}).json()["investigations"]
                assert [item["investigation_id"] for item in limited] == [memory_only_id, duplicate_id]

                individual = client.get(f"/internal/investigations/{standalone_id}")
                assert individual.status_code == 200
                assert individual.json()["report"] == report_by_id[standalone_id]["report"]
                assert individual.json()["created_at"] == report_by_id[standalone_id]["created_at"]
                duplicate_individual = client.get(f"/internal/investigations/{duplicate_id}").json()
                assert duplicate_individual["report"] == "In-memory duplicate wins"

        after = snapshot_report_tree(REAL_REPORTS)
        assert before == after, "Investigation history regression changed real runtime reports."


if __name__ == "__main__":
    run_history_regression()
    print("Investigation history regression tests passed!")
