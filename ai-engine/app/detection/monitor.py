
import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from app.remediation.manager import RemediationManager
from app.detection.detector import IncidentDetector

from app.detection.rules import (
    MONITOR_INTERVAL_SECONDS,
    METRIC_CONFIRMATION_CYCLES,
    RECOVERY_CONFIRMATION_CYCLES,
)

from app.schemas.incident import (
    DetectionSignal,
    Incident,
)

from app.workflows.investigation import investigate


REPORT_DIRECTORY = (
    Path(__file__).resolve().parents[2]
    / "reports"
    / "incidents"
)


class IncidentMonitor:

    def __init__(self):

        self.detector = IncidentDetector()

        self.remediation_enabled = (
            os.getenv(
                "NETSENTINEL_REMEDIATION_ENABLED", "false"
            ).strip().lower() == "true"
        )
        self.remediation_manager = (
            RemediationManager()
            if self.remediation_enabled
            else None
        )

        self.active_incidents: dict[
            str, Incident
        ] = {}

        self.incident_history: list[
            Incident
        ] = []

        self.detection_counts: dict[
            str, int
        ] = {}

        self.recovery_counts: dict[
            str, int
        ] = {}

        self.cycle = 0

        REPORT_DIRECTORY.mkdir(
            parents=True,
            exist_ok=True,
        )

    @staticmethod
    def log(message: str):

        timestamp = datetime.now(
            timezone.utc
        ).isoformat()

        print(
            f"[{timestamp}] {message}",
            flush=True,
        )

    def save_incident(
        self,
        incident: Incident,
    ):

        output_file = (
            REPORT_DIRECTORY
            / f"{incident.incident_id}.json"
        )

        temporary_file = output_file.with_suffix(
            ".tmp"
        )

        temporary_file.write_text(
            incident.model_dump_json(indent=2),
            encoding="utf-8",
        )

        temporary_file.replace(output_file)

    def save_investigation(
        self,
        result: dict,
    ):

        output_file = (
            REPORT_DIRECTORY
            / f'{result["investigation_id"]}-investigation.json'
        )

        report = {
            key: value
            for key, value in result.items()
            if key != "messages"
        }

        temporary_file = output_file.with_suffix(
            ".tmp"
        )

        temporary_file.write_text(
            json.dumps(
                report,
                indent=2,
                ensure_ascii=False,
                default=str,
            ),
            encoding="utf-8",
        )

        temporary_file.replace(output_file)

    def create_incident(
        self,
        signal: DetectionSignal,
    ) -> Incident:

        incident = Incident(
            fingerprint=signal.fingerprint,
            service=signal.service,
            title=signal.description,
            severity=signal.severity,
            signal=signal,
        )

        self.active_incidents[
            signal.fingerprint
        ] = incident

        self.incident_history.append(
            incident
        )

        self.save_incident(incident)

        self.log(
            f"INCIDENT DETECTED | "
            f"{incident.incident_id} | "
            f"{incident.severity.upper()} | "
            f"{incident.title}"
        )

        return incident

    async def investigate_incident(
        self,
        incident: Incident,
    ):

        incident.status = "investigating"

        self.save_incident(incident)

        self.log(
            f"INVESTIGATION STARTED | "
            f"{incident.incident_id}"
        )

        query = (
            "An automated monitoring rule detected "
            "an operational anomaly in MiniCommerce.\n\n"
            f"Affected service: {incident.service}\n"
            f"Detection rule: {incident.signal.rule}\n"
            f"Severity: {incident.severity}\n"
            f"Observation: {incident.signal.description}\n"
            f"Observed value: "
            f"{incident.signal.observed_value}\n"
            f"Threshold: {incident.signal.threshold}\n"
            f"Detection time: {incident.detected_at}\n\n"
            "Treat the detection signal as an initial "
            "observation, not a confirmed root cause. "
            "Investigate using live evidence. "
            "Determine the operational impact, "
            "correlate relevant upstream and downstream "
            "services, identify the probable root cause, "
            "and recommend safe remediation and "
            "recovery verification."
        )

        try:

            result = await asyncio.wait_for(
                investigate(query),
                timeout=180,
            )

            incident.investigation_id = (
                result["investigation_id"]
            )

            incident.investigation_report = (
                result["final_report"]
            )

            incident.investigation_status = (
                result["status"]
            )

            self.save_investigation(result)

            if result["status"] in (
                "completed",
                "budget_exhausted",
            ):

                incident.status = "investigated"

            else:

                incident.status = (
                    "investigation_failed"
                )

            self.log(
                f"INVESTIGATION FINISHED | "
                f"{incident.incident_id} | "
                f"{incident.status} | "
                f"Tools: {result['tool_calls']}"
            )

        except Exception as exc:

            incident.status = (
                "investigation_failed"
            )

            incident.investigation_status = (
                "failed"
            )

            incident.investigation_report = (
                f"Investigation failed: "
                f"{type(exc).__name__}"
            )

            self.log(
                f"INVESTIGATION FAILED | "
                f"{incident.incident_id} | "
                f"{type(exc).__name__}"
            )

        finally:

            self.save_incident(incident)

    async def remediate_incident(self, incident: Incident):

        if not self.remediation_enabled:
            return

        manager = self.remediation_manager
        if manager is None:
            return

        if incident.status != "investigated":
            return

        if incident.remediation_id is not None:
            return

        # Initial live integration: stopped application containers only.
        if incident.signal.rule != "service_unavailable":
            return

        if incident.signal.observed_value not in ("exited", "created"):
            return

        try:
            request = manager.propose(incident)

            if request is None:
                self.log(
                    f"REMEDIATION SKIPPED | {incident.service} | "
                    "No permitted recovery action."
                )
                return

            incident.remediation_id = request.remediation_id
            incident.remediation_action = request.action
            incident.remediation_status = request.status
            self.save_incident(incident)

            self.log(
                f"REMEDIATION PROPOSED | {incident.service} | "
                f"{request.action}"
            )

            print("\n=== INVESTIGATION REPORT ===", flush=True)
            # Escape terminal control characters in untrusted AI output.
            report = incident.investigation_report or ""
            print("".join(c if c.isprintable() or c in "\n\t" else repr(c)[1:-1]
                          for c in report), flush=True)
            print("=== END INVESTIGATION REPORT ===\n", flush=True)

            request = await manager.request_approval(request)
            incident.remediation_status = request.status
            self.save_incident(incident)

            if request.status != "approved":
                self.log(
                    f"REMEDIATION NOT EXECUTED | {incident.service} | "
                    f"{request.status}"
                )
                return

            request = await manager.execute_approved(request)
            incident.remediation_status = request.status
            incident.remediation_error = request.error
            self.save_incident(incident)

            self.log(
                f"REMEDIATION FINISHED | {incident.service} | "
                f"{request.status}"
            )
            # Independent detection cycles confirm incident resolution.

        except Exception as exc:
            incident.remediation_status = "pipeline_error"
            incident.remediation_error = (
                f"Remediation pipeline error: {type(exc).__name__}"
            )
            self.save_incident(incident)
            self.log(
                f"REMEDIATION ERROR | {incident.service} | "
                f"{type(exc).__name__}"
            )

    def resolve_incident(
        self,
        fingerprint: str,
    ):

        incident = self.active_incidents.pop(
            fingerprint
        )

        incident.status = "resolved"

        incident.resolved_at = datetime.now(
            timezone.utc
        )

        self.detection_counts.pop(
            fingerprint,
            None,
        )

        self.recovery_counts.pop(
            fingerprint,
            None,
        )

        self.save_incident(incident)

        self.log(
            f"INCIDENT RESOLVED | "
            f"{incident.incident_id} | "
            f"{incident.service}"
        )

    async def scan_once(self):

        self.cycle += 1

        result = await self.detector.scan()

        signals = {
            signal.fingerprint: signal
            for signal in result["signals"]
        }

        checked = set(
            result["checked"]
        )

        self.log(
            f"CYCLE {self.cycle} | "
            f"Checked: {len(checked)} | "
            f"Anomalies: {len(signals)} | "
            f"Active incidents: "
            f"{len(self.active_incidents)}"
        )

        for error in result["errors"]:

            self.log(
                f"COLLECTION WARNING | {error}"
            )

        new_incidents = []

        # Reset pending confirmation counters when
        # a condition is normal or cannot be observed.

        for fingerprint in list(
            self.detection_counts
        ):

            if fingerprint not in signals:

                self.detection_counts.pop(
                    fingerprint,
                    None,
                )

        # Confirm new anomalies.

        for fingerprint, signal in signals.items():

            self.recovery_counts[
                fingerprint
            ] = 0

            # Prevent duplicate investigations.

            if fingerprint in self.active_incidents:
                continue

            count = (
                self.detection_counts.get(
                    fingerprint,
                    0,
                )
                + 1
            )

            self.detection_counts[
                fingerprint
            ] = count

            required_cycles = (
                1
                if signal.source == "docker"
                else METRIC_CONFIRMATION_CYCLES
            )

            if count < required_cycles:

                self.log(
                    f"ANOMALY PENDING | "
                    f"{fingerprint} | "
                    f"{count}/{required_cycles}"
                )

                continue

            incident = self.create_incident(
                signal
            )

            new_incidents.append(
                incident
            )

        # Check whether existing incidents recovered.

        for fingerprint in list(
            self.active_incidents
        ):

            if fingerprint in signals:
                continue

            # Missing evidence must not count
            # as recovery.

            if fingerprint not in checked:

                self.recovery_counts[
                    fingerprint
                ] = 0

                continue

            count = (
                self.recovery_counts.get(
                    fingerprint,
                    0,
                )
                + 1
            )

            self.recovery_counts[
                fingerprint
            ] = count

            self.log(
                f"RECOVERY PENDING | "
                f"{fingerprint} | "
                f"{count}/"
                f"{RECOVERY_CONFIRMATION_CYCLES}"
            )

            if count >= RECOVERY_CONFIRMATION_CYCLES:

                self.resolve_incident(
                    fingerprint
                )

        # Investigate newly confirmed incidents.

        for incident in new_incidents:

            await self.investigate_incident(
                incident
            )

            await self.remediate_incident(incident)

    async def run(self):

        mode = (
            "CONTROLLED REMEDIATION"
            if self.remediation_enabled
            else "READ-ONLY INVESTIGATION"
        )
        self.log(f"OPERATING MODE | {mode}")

        self.log(
            "NetSentinel monitoring started"
        )

        self.log(
            f"Monitoring interval: "
            f"{MONITOR_INTERVAL_SECONDS} seconds"
        )

        try:

            while True:

                try:

                    await self.scan_once()

                except Exception as exc:

                    self.log(
                        f"MONITOR ERROR | "
                        f"{type(exc).__name__}"
                    )

                await asyncio.sleep(
                    MONITOR_INTERVAL_SECONDS
                )

        finally:

            self.log(
                "NetSentinel monitoring stopped"
            )


async def main():

    monitor = IncidentMonitor()

    await monitor.run()


if __name__ == "__main__":

    try:

        asyncio.run(main())

    except KeyboardInterrupt:

        print("\nMonitoring terminated by user.")
