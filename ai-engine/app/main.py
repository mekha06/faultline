from __future__ import annotations

import os
import json
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from app.api.runtime import Runtime, parse_uuid
from app.config import settings
from app.tools.infrastructure import InfrastructureTools
from app.tools.metrics import MetricsTools


class ErrorBody(BaseModel):
    success: Literal[False] = False
    error: dict[str, str]
    timestamp: str


class StartMonitorBody(BaseModel):
    remediation_enabled: bool = False


class InvestigationBody(BaseModel):
    query: str = Field(min_length=1, max_length=4000)

    @field_validator("query")
    @classmethod
    def nonblank_query(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Investigation query cannot be blank.")
        return value


class ApprovalBody(BaseModel):
    operator: str = Field(min_length=1, max_length=120)


class RejectionBody(ApprovalBody):
    reason: str = Field(min_length=1, max_length=1000)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.runtime = Runtime(getattr(app.state, "report_root", None))
    app.state.started_at = datetime.now(timezone.utc)
    yield
    await app.state.runtime.close()


internal = APIRouter(prefix="/internal")


def runtime(request: Request) -> Runtime:
    return request.app.state.runtime


def error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content=ErrorBody(error={"code": code, "message": message}, timestamp=datetime.now(timezone.utc).isoformat()).model_dump(mode="json"))


async def unexpected_error(_: Request, exc: Exception):
    # Avoid exposing exception text, paths, credentials, or upstream payloads.
    return error(500, "internal_error", f"Request failed ({type(exc).__name__}).")


async def invalid_request(_: Request, __: RequestValidationError):
    return error(422, "invalid_input", "Request input failed validation.")


@internal.get("/health")
async def health(request: Request):
    engine = {"available": True}
    return {"success": True, "backend": "available", "engine": engine, "timestamp": datetime.now(timezone.utc).isoformat()}


@internal.get("/infrastructure")
async def infrastructure():
    try:
        return await InfrastructureTools().get_infrastructure_summary()
    except Exception as exc:
        return error(503, "infrastructure_unavailable", f"Infrastructure inventory unavailable ({type(exc).__name__}).")


@internal.get("/metrics")
async def metric(service: str = Query(default="all", max_length=80), metric_name: str | None = Query(default=None, alias="metric")):
    if not metric_name:
        return error(400, "invalid_input", "The metric query parameter is required.")
    try:
        return await MetricsTools().get_metric(metric_name, service)
    except ValueError:
        return error(400, "invalid_input", "Unsupported metric or service.")
    except Exception as exc:
        return error(503, "metrics_unavailable", f"Metrics unavailable ({type(exc).__name__}).")


@internal.get("/monitor/status")
async def monitor_status(request: Request):
    return runtime(request).monitor_status()


@internal.post("/monitor/start")
async def monitor_start(body: StartMonitorBody, request: Request):
    try:
        return await runtime(request).start_monitor(body.remediation_enabled)
    except RuntimeError as exc:
        return error(409, "state_conflict", str(exc))


@internal.post("/monitor/stop")
async def monitor_stop(request: Request):
    return await runtime(request).stop_monitor()


@internal.get("/incidents")
async def incidents(request: Request, status: str | None = None, limit: int = Query(default=100, ge=1, le=500)):
    items = runtime(request).monitor.incident_history
    if status:
        items = [item for item in items if item.status == status]
    return {"incidents": [item.model_dump(mode="json") for item in sorted(items, key=lambda item: item.detected_at, reverse=True)[:limit]]}


@internal.get("/incidents/{incident_id}")
async def incident_get(incident_id: str, request: Request):
    try:
        resource_id = parse_uuid(incident_id)
    except ValueError:
        return error(400, "invalid_id", "Incident ID must be a UUID.")
    incident = next((item for item in runtime(request).monitor.incident_history if item.incident_id == resource_id), None)
    if not incident:
        return error(404, "not_found", "Incident not found.")
    report_path = runtime(request).report_root / "incidents" / f"{incident.investigation_id}-investigation.json"
    linked_report = None
    if incident.investigation_id:
        if report_path.exists():
            try:
                linked_report = json.loads(report_path.read_text(encoding="utf-8"))
            except Exception:
                linked_report = None
    return {"incident": incident.model_dump(mode="json"), "investigation": linked_report}


@internal.post("/investigations", status_code=202)
async def investigation_create(body: InvestigationBody, request: Request):
    return await runtime(request).create_investigation(body.query.strip())


@internal.get("/investigations")
async def investigations_list(request: Request, limit: int = Query(default=100, ge=1, le=500)):
    rt = runtime(request)
    return {"investigations": rt.load_investigation_reports()[:limit]}


@internal.get("/investigations/{investigation_id}")
async def investigation_get(investigation_id: str, request: Request):
    try:
        resource_id = parse_uuid(investigation_id)
    except ValueError:
        return error(400, "invalid_id", "Investigation ID must be a UUID.")
    job = runtime(request).get_job(resource_id)
    if job is None:
        return error(404, "not_found", "Investigation not found.")
    return job


@internal.get("/remediations")
async def remediations(request: Request, status: str | None = None):
    manager = runtime(request).monitor.remediation_manager
    items = list(manager.requests.values()) if manager else []
    if status:
        items = [item for item in items if item.status == status]
    return {"remediations": [item.model_dump(mode="json") for item in items]}


@internal.get("/remediations/{remediation_id}")
async def remediation_get(remediation_id: str, request: Request):
    try:
        resource_id = parse_uuid(remediation_id)
    except ValueError:
        return error(400, "invalid_id", "Remediation ID must be a UUID.")
    manager = runtime(request).monitor.remediation_manager
    item = manager.requests.get(resource_id) if manager else None
    if item is None:
        return error(404, "not_found", "Remediation not found.")
    return item.model_dump(mode="json")


@internal.post("/remediations/{remediation_id}/approve", status_code=202)
async def remediation_approve(remediation_id: str, body: ApprovalBody, request: Request):
    return await remediation_decision(remediation_id, body.operator, True, None, request)


@internal.post("/remediations/{remediation_id}/reject")
async def remediation_reject(remediation_id: str, body: RejectionBody, request: Request):
    return await remediation_decision(remediation_id, body.operator, False, body.reason, request)


async def remediation_decision(remediation_id: str, operator: str, approve: bool, reason: str | None, request: Request):
    try:
        resource_id = parse_uuid(remediation_id)
    except ValueError:
        return error(400, "invalid_id", "Remediation ID must be a UUID.")
    if not operator.strip():
        return error(400, "invalid_input", "Operator identity is required.")
    try:
        item = await runtime(request).decide(resource_id, operator, approve, reason)
        return item.model_dump(mode="json")
    except KeyError:
        return error(404, "not_found", "Remediation not found.")
    except PermissionError:
        return error(403, "policy_denied", "Remediation is disabled.")
    except ValueError:
        return error(403, "policy_denied", "Remediation approval was denied by policy.")
    except RuntimeError as exc:
        return error(409, "state_conflict", str(exc))


def create_app(report_root: Path | str | None = None) -> FastAPI:
    application = FastAPI(title="NetSentinel Internal API", version="0.6.0", lifespan=lifespan)
    application.state.report_root = Path(report_root).resolve() if report_root is not None else None
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")],
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    application.add_exception_handler(Exception, unexpected_error)
    application.add_exception_handler(RequestValidationError, invalid_request)
    application.include_router(internal)
    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.api_host, port=settings.api_port, workers=1)

