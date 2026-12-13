"""Phase 12 HTTP and fetch-based SSE transport."""
import asyncio
import re
import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.errors import Conflict
from app.schemas import MarketBrief, VerificationResult
from app.schemas.execution import PublicExecutionEvent
from app.schemas.api import Accepted, EvidencePage, Pending, Problem, Resume, Snapshot, Start
from app.services.report_export import render
from app.schemas.common import RunStatus as S
from app.services.run_manager import Manager, Run

router = APIRouter(prefix="/api/v1/runs", tags=["Research"], responses={
    code: {"model": Problem} for code in (401, 403, 404, 409, 410, 413, 422, 429, 500, 503)})
bearer = HTTPBearer(auto_error=False)


async def manager(request: Request) -> Manager:
    return request.app.state.manager


Registry = Annotated[Manager, Depends(manager)]


async def authorized(run_id: str, registry: Registry,
                     auth: HTTPAuthorizationCredentials | None = Depends(bearer)) -> Run:
    if not auth:
        raise Conflict("unauthorized", "Bearer capability required.", 401)
    run = registry.runs.get(run_id)
    if not run:
        if run_id in registry.expired:
            raise Conflict("expired", "Research session expired.", 410)
        raise Conflict("unknown_run", "Unknown run.", 404)
    if not secrets.compare_digest(run.token.encode(), auth.credentials.encode()):
        raise Conflict("forbidden", "Invalid run capability.", 403)
    return run


Owned = Annotated[Run, Depends(authorized)]


@router.post("", status_code=202)
async def start(body: Start, registry: Registry,
                idempotency_key: str | None = Header(None, min_length=1, max_length=128),
                x_client_session: str | None = Header(None, pattern="^[a-zA-Z0-9_-]{32,128}$")) -> Accepted:
    """Start research. Pair an optional retry key with a secret, random client session."""
    run = registry.start(body, x_client_session, idempotency_key)
    return Accepted(**run.snapshot().model_dump(), capability=run.token, url=f"{router.prefix}/{run.run_id}")


@router.get("/{run_id}")
async def status(run: Owned) -> Snapshot:
    return run.snapshot()


@router.get("/{run_id}/interrupt")
async def interrupt(run: Owned) -> Pending:
    if not run.pending:
        raise Conflict("not_paused", "No pending interrupt.", run_id=run.run_id)
    return run.pending


@router.post("/{run_id}/resume", status_code=202)
async def resume(run: Owned, body: Resume, registry: Registry) -> Snapshot:
    registry.resume(run, body)
    return run.snapshot()


@router.post("/{run_id}/cancel", status_code=202)
async def cancel(run: Owned) -> Snapshot:
    run.cancel()
    return run.snapshot()


@router.get("/{run_id}/events", response_class=StreamingResponse,
            responses={200: {"model": PublicExecutionEvent,
                             "description": "SSE frames. The model describes each JSON data field.",
                             "content": {"text/event-stream": {"schema": {"type": "string"}}}}})
async def events(run: Owned, registry: Registry, last_event_id: int = Header(0, ge=0)):
    """Replay after Last-Event-ID and follow until terminal. A reset requires a new snapshot."""
    if last_event_id > run.sequence:
        raise Conflict("future_cursor", "Cursor exceeds current sequence.", run_id=run.run_id)
    return StreamingResponse(run.stream(last_event_id, registry.cfg.heartbeat_seconds),
                             media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/{run_id}/evidence")
async def evidence(run: Owned, metric_id: str | None = None, posting_id: str | None = None,
                   evidence_id: str | None = None, dimension: str | None = None,
                   offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)) -> EvidencePage:
    rows = [r for r in run.evidence if (metric_id is None or r.metric_id == metric_id)
            and (posting_id is None or posting_id in r.supporting_posting_ids)
            and (evidence_id is None or evidence_id == r.evidence_id)
            and (dimension is None or r.metric_id.split(".")[0] == dimension)]
    return EvidencePage(total=len(rows), offset=offset, items=rows[offset:offset+limit])


@router.get("/{run_id}/verification")
async def verification(run: Owned) -> VerificationResult:
    audit = run.state.get("verification_result")
    if not audit or (run.status != S.COMPLETED and
                     (not run.reason or run.reason.code != "verification_blocked")):
        raise Conflict("audit_unavailable", "No final audit available.", run_id=run.run_id)
    return audit


async def published(run: Owned):
    if run.status != S.COMPLETED:
        if run.reason and run.reason.code == "verification_blocked":
            raise Conflict(run.reason.code, run.reason.message, run_id=run.run_id)
        raise Conflict("report_unavailable", "No published report.", run_id=run.run_id)
    brief = run.state["final_brief"]
    try:
        return await asyncio.to_thread(render, brief)
    except ValueError:
        raise Conflict("verification_blocked", "Report failed publication checks.", run_id=run.run_id)


Published = Annotated[dict, Depends(published)]


@router.get("/{run_id}/report", response_model=MarketBrief)
async def report(data: Published):
    return Response(data["json"], media_type="application/json")


def download(run, data, extension, mime):
    role = run.state["final_brief"].request.job_role
    slug = re.sub("[^a-zA-Z0-9_-]+", "-", role)[:48]
    name = f"brief-{slug}-{run.run_id}.{extension}"
    return Response(data[extension], media_type=mime,
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/{run_id}/export/json", response_model=MarketBrief)
async def export_json(run: Owned, data: Published):
    return download(run, data, "json", "application/json")


@router.get("/{run_id}/export/markdown", response_class=Response,
            responses={200: {"content": {"text/markdown": {"schema": {"type": "string"}}}}})
async def export_markdown(run: Owned, data: Published):
    return download(run, data, "md", "text/markdown")
