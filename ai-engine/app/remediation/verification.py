
import asyncio
import subprocess
import time

from datetime import datetime, timezone
from pathlib import Path

from app.schemas.remediation import RemediationRequest
from app.remediation.policy import RemediationPolicy
from app.tools.infrastructure import InfrastructureTools


PROJECT_ROOT = Path(__file__).resolve().parents[3]

PROJECT_NAME = "netsentinel"

MAX_VERIFICATION_ATTEMPTS = 12
VERIFICATION_INTERVAL_SECONDS = 5
PROBE_TIMEOUT_SECONDS = 10


class RecoveryVerifier:

    def __init__(self):
        self.infrastructure = InfrastructureTools()
        self.policy = RemediationPolicy()

    @staticmethod
    def utc_now():
        return datetime.now(timezone.utc)

    def _run_probe(self, command: list[str]) -> dict:

        try:
            result = subprocess.run(
                command,
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                timeout=PROBE_TIMEOUT_SECONDS,
                shell=False,
            )

            return {
                "success": result.returncode == 0,
                "return_code": result.returncode,
                "stdout": result.stdout.strip()[:1000],
                "stderr": result.stderr.strip()[:1000],
            }

        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "message": "Verification probe timed out.",
            }

        except OSError as exc:
            return {
                "success": False,
                "message": (
                    f"Probe failed: {type(exc).__name__}"
                ),
            }

    async def _check_application(
        self,
        service: str,
    ) -> dict:

        script = """
        (async () => {
            for (const path of ['/health', '/ready']) {
                const response = await fetch(
                    'http://127.0.0.1:3000' + path,
                    {
                        signal: AbortSignal.timeout(2500)
                    }
                );

                console.log(path + ': ' + response.status);

                if (!response.ok) {
                    process.exitCode = 1;
                }
            }
        })().catch(error => {
            console.error(error.message);
            process.exitCode = 1;
        });
        """

        command = [
            "docker",
            "compose",
            "-p",
            PROJECT_NAME,
            "exec",
            "-T",
            service,
            "node",
            "-e",
            script,
        ]

        return await asyncio.to_thread(
            self._run_probe,
            command,
        )

    async def _check_fault_removed(
        self,
        service: str,
    ) -> dict:

        script = """
        const fs = require('fs');

        const exists = fs.existsSync(
            '/tmp/netsentinel-fault.json'
        );

        console.log(
            exists ? 'Fault file exists' : 'Fault file absent'
        );

        process.exitCode = exists ? 1 : 0;
        """

        command = [
            "docker",
            "compose",
            "-p",
            PROJECT_NAME,
            "exec",
            "-T",
            service,
            "node",
            "-e",
            script,
        ]

        return await asyncio.to_thread(
            self._run_probe,
            command,
        )

    async def verify(
        self,
        request: RemediationRequest,
    ) -> dict:

        if request.status != "verifying":
            return {
                "success": False,
                "message": (
                    "Request is not awaiting verification."
                ),
            }

        if not (
            request.execution_result
            and request.execution_result.get("success")
        ):
            return {
                "success": False,
                "message": (
                    "Successful execution is required "
                    "before verification."
                ),
            }

        decision = self.policy.evaluate(request)

        if not decision.allowed:
            return {
                "success": False,
                "message": decision.reason,
            }

        started = time.monotonic()
        attempts = []

        for attempt_number in range(
            1,
            MAX_VERIFICATION_ATTEMPTS + 1,
        ):

            attempt = {
                "attempt": attempt_number,
                "timestamp": self.utc_now().isoformat(),
                "container_running": False,
                "container_healthy": False,
                "application_ready": False,
                "fault_removed": None,
                "success": False,
            }

            try:
                container = (
                    await self.infrastructure.inspect_container(
                        request.service
                    )
                )

                attempt["container_status"] = (
                    container.get("status")
                )

                attempt["container_running"] = (
                    container.get("status") == "running"
                    and container.get("running") is True
                    and not container.get("paused", False)
                    and not container.get("restarting", False)
                )

                health = container.get("health")

                if isinstance(health, dict):
                    health_status = health.get("status")
                else:
                    health_status = health

                attempt["health_status"] = health_status

                attempt["container_healthy"] = (
                    health_status == "healthy"
                )

                if (
                    attempt["container_running"]
                    and attempt["container_healthy"]
                ):

                    application_result = (
                        await self._check_application(
                            request.service
                        )
                    )

                    attempt["application_probe"] = (
                        application_result
                    )

                    attempt["application_ready"] = (
                        application_result.get("success")
                        is True
                    )

                    if (
                        request.action
                        == "clear_injected_fault"
                    ):

                        fault_result = (
                            await self._check_fault_removed(
                                request.service
                            )
                        )

                        attempt["fault_probe"] = fault_result

                        attempt["fault_removed"] = (
                            fault_result.get("success")
                            is True
                        )

                fault_check_passed = (
                    request.action != "clear_injected_fault"
                    or attempt["fault_removed"] is True
                )

                attempt["success"] = (
                    attempt["container_running"]
                    and attempt["container_healthy"]
                    and attempt["application_ready"]
                    and fault_check_passed
                )

            except Exception as exc:

                attempt["error"] = (
                    f"Verification error: "
                    f"{type(exc).__name__}"
                )

            attempts.append(attempt)

            print(
                f"Verification attempt "
                f"{attempt_number}/"
                f"{MAX_VERIFICATION_ATTEMPTS} | "
                f"Running: {attempt['container_running']} | "
                f"Healthy: {attempt['container_healthy']} | "
                f"Ready: {attempt['application_ready']}",
                flush=True,
            )

            if attempt["success"]:

                result = {
                    "success": True,
                    "service": request.service,
                    "action": request.action,
                    "message": (
                        "Target service recovery verified."
                    ),
                    "attempt_count": len(attempts),
                    "attempts": attempts,
                    "verified_at": self.utc_now().isoformat(),
                    "duration_seconds": round(
                        time.monotonic() - started, 3
                    ),
                    "business_flow_verified": False,
                }

                request.verification_result = result
                request.status = "succeeded"
                request.completed_at = self.utc_now()

                return result

            if attempt_number < MAX_VERIFICATION_ATTEMPTS:

                await asyncio.sleep(
                    VERIFICATION_INTERVAL_SECONDS
                )

        result = {
            "success": False,
            "service": request.service,
            "action": request.action,
            "message": (
                "Recovery could not be verified "
                "within the configured attempts."
            ),
            "attempt_count": len(attempts),
            "attempts": attempts,
            "duration_seconds": round(
                time.monotonic() - started, 3
            ),
            "business_flow_verified": False,
        }

        request.verification_result = result
        request.status = "verification_failed"
        request.completed_at = self.utc_now()
        request.error = result["message"]

        return result
