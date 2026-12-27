"""Dry-run-first quarantine for confirmed API smoke fixture reports."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID


PLACEHOLDER_INVESTIGATION_ID = "00000000-0000-4000-8000-000000000001"
CONFIRMATION_TEXT = "QUARANTINE CONFIRMED SYNTHETIC REPORTS"
DEFAULT_REPORT_ROOT = Path(__file__).resolve().parents[1] / "reports"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def is_confirmed_synthetic_incident(value: dict[str, Any]) -> bool:
    """Match the API smoke fixture by its placeholder and complete signature."""
    signal = value.get("signal")
    if not isinstance(signal, dict):
        return False
    try:
        UUID(str(value.get("incident_id", "")))
    except ValueError:
        return False
    return all((
        value.get("investigation_id") == PLACEHOLDER_INVESTIGATION_ID,
        value.get("service") == "payment-service",
        value.get("title") == "Payment service stopped.",
        value.get("severity") == "critical",
        value.get("status") in {"investigated", "investigation_failed", "resolved"},
        value.get("investigation_report") == "Investigation completed.",
        signal.get("rule") == "service_unavailable",
        signal.get("service") == "payment-service",
        signal.get("severity") == "critical",
        signal.get("source") == "docker",
        signal.get("description") == "Payment service stopped.",
        signal.get("observed_value") == "exited",
        signal.get("threshold") is None,
    ))


def find_confirmed_records(report_root: Path) -> list[Path]:
    incident_directory = report_root / "incidents"
    remediation_directory = report_root / "remediation"
    if not incident_directory.exists():
        return []

    incidents: dict[str, dict[str, Any]] = {}
    linked_remediation_ids: set[str] = set()
    records: list[Path] = []
    for path in sorted(incident_directory.glob("*.json")):
        if path.name.endswith("-investigation.json"):
            continue
        value = read_json(path)
        if value and is_confirmed_synthetic_incident(value):
            incident_id = str(value["incident_id"])
            incidents[incident_id] = value
            if value.get("remediation_id"):
                linked_remediation_ids.add(str(value["remediation_id"]))
            records.append(path)

    if incidents:
        for incident in incidents.values():
            investigation_id = incident.get("investigation_id")
            linked_report = incident_directory / f"{investigation_id}-investigation.json"
            if linked_report.is_file():
                records.append(linked_report)

        if remediation_directory.exists():
            for path in sorted(remediation_directory.glob("*.json")):
                if path.name == "audit-events.jsonl":
                    continue
                value = read_json(path)
                if value and (
                    value.get("incident_id") in incidents
                    or str(value.get("remediation_id", path.stem)) in linked_remediation_ids
                    or path.stem in linked_remediation_ids
                ):
                    records.append(path)

    return sorted(set(records))


def quarantine(report_root: Path, destination: Path, apply: bool) -> list[Path]:
    report_root = report_root.resolve()
    destination = destination.resolve()
    try:
        destination.relative_to(report_root)
    except ValueError:
        pass
    else:
        raise ValueError("Quarantine destination must be outside the active report root.")

    records = find_confirmed_records(report_root)
    incident_count = sum(1 for item in records if item.parent.name == "incidents" and not item.name.endswith("-investigation.json"))
    investigation_count = sum(1 for item in records if item.parent.name == "incidents" and item.name.endswith("-investigation.json"))
    remediation_count = sum(1 for item in records if item.parent.name == "remediation")
    print(f"Active report root: {report_root}")
    print(f"Quarantine destination: {destination}")
    print(f"Confirmed synthetic incidents: {incident_count}")
    print(f"Linked investigation reports: {investigation_count}")
    print(f"Associated remediation records: {remediation_count}")
    print(f"Confirmed synthetic records total: {len(records)}")
    for path in records:
        print(f"  {path.relative_to(report_root)}  sha256={sha256(path)}")
    print("Audit history: remediation/audit-events.jsonl will be preserved in place.")

    if not apply or not records:
        print("Dry run only. No files changed.")
        return records

    destination.mkdir(parents=True, exist_ok=False)
    manifest: list[dict[str, str]] = []
    for source in records:
        relative = source.relative_to(report_root)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        if sha256(source) != sha256(target):
            raise OSError(f"Backup hash verification failed for {relative}")
        manifest.append({"path": str(relative), "sha256": sha256(target)})

    manifest_path = destination / "quarantine-manifest.json"
    manifest_path.write_text(
        json.dumps({"created_at": datetime.now(timezone.utc).isoformat(), "records": manifest}, indent=2),
        encoding="utf-8",
    )

    # Backups are verified before active copies are moved out of report directories.
    for source in records:
        source.unlink()
    print(f"Quarantined {len(records)} records with a verified backup at {destination}")
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-root", type=Path, default=DEFAULT_REPORT_ROOT)
    parser.add_argument("--quarantine-root", type=Path)
    parser.add_argument("--apply", action="store_true", help="Back up and move confirmed records out of active reports.")
    parser.add_argument("--confirm", default="", help="Must exactly equal the printed confirmation phrase.")
    args = parser.parse_args(argv)
    report_root = args.report_root.resolve()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = args.quarantine_root or report_root.parent / f"reports-quarantine-{stamp}"

    if args.apply and args.confirm != CONFIRMATION_TEXT:
        print(f"Refusing to apply. Repeat with --confirm \"{CONFIRMATION_TEXT}\" after reviewing the dry run.", file=sys.stderr)
        return 2
    try:
        quarantine(report_root, destination, apply=args.apply)
    except (OSError, ValueError) as exc:
        print(f"Quarantine failed safely: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
