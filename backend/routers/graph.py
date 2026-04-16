# backend/routers/graph.py
import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from database import async_session, get_db
from graph.builder import build_graph
from services.conversation_service import get_graph_state_by_run_id
from services.graph_service import GraphService

router = APIRouter(tags=["graph"])

# Compiled graph — instantiated once at module load, reused across requests
_compiled_graph = build_graph()


def get_graph_service() -> GraphService:
    return GraphService(graph=_compiled_graph)


class GraphRunRequest(BaseModel):
    message: str
    channel_id: str
    mode: Literal["discuss", "debate"]
    team_id: str | None = None  # optional — derived from channel binding if omitted


class SummarizeRequest(BaseModel):
    conversation_id: str


class AskRequest(BaseModel):
    message: str
    channel_id: str
    role: Literal["pm", "engineer", "marketing", "finance", "ceo"]
    team_id: str | None = None  # optional — derived from channel binding if omitted


@router.post("/graph/ask")
async def graph_ask(
    req: AskRequest,
    db: AsyncSession = Depends(get_db),
    service: GraphService = Depends(get_graph_service),
):
    """Run a single agent — no graph, no discussion. Returns one response."""
    return await service.ask(
        db=db,
        message=req.message,
        team_id=req.team_id,
        channel_id=req.channel_id,
        role=req.role,
    )


@router.post("/graph/run")
async def graph_run(
    req: GraphRunRequest,
    db: AsyncSession = Depends(get_db),
    service: GraphService = Depends(get_graph_service),
):
    return await service.run(
        db=db,
        message=req.message,
        team_id=req.team_id,
        channel_id=req.channel_id,
        mode=req.mode,
    )


@router.get("/graph/state/{run_id}")
async def get_graph_state(run_id: str, db: AsyncSession = Depends(get_db)):
    record = await get_graph_state_by_run_id(db, run_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"No graph state found for run_id: {run_id}")
    return {
        "run_id": record.run_id,
        "conversation_id": str(record.conversation_id),
        "graph_type": record.graph_type,
        "current_node": record.current_node,
        "phase": record.phase,
        "disagreement_detected": record.disagreement_detected,
        "state_snapshot": record.state_snapshot,
        "updated_at": record.updated_at.isoformat() if record.updated_at else None,
    }


@router.post("/graph/stream")
async def graph_stream(
    req: GraphRunRequest,
    service: GraphService = Depends(get_graph_service),
):
    """
    SSE endpoint — emits one `event: agent` line per agent response as it finishes,
    then `event: done` when the full graph completes.

    Note: we manage the DB session manually here (NOT via Depends) because FastAPI
    closes dependency-managed sessions when the endpoint function returns, which
    happens before the StreamingResponse generator starts iterating.
    """
    import logging
    log = logging.getLogger("graph.stream")

    async def event_generator():
        async with async_session() as db:
            try:
                async for event in service.stream(
                    db=db,
                    message=req.message,
                    team_id=req.team_id,
                    channel_id=req.channel_id,
                    mode=req.mode,
                ):
                    name = event.get("event", "agent")
                    yield f"event: {name}\ndata: {json.dumps(event)}\n\n"
            except HTTPException as exc:
                log.exception("graph_stream HTTPException")
                err = {"event": "error", "detail": exc.detail, "status_code": exc.status_code}
                yield f"event: error\ndata: {json.dumps(err)}\n\n"
            except Exception as exc:
                log.exception("graph_stream unexpected error")
                err = {"event": "error", "detail": f"{type(exc).__name__}: {exc}"}
                yield f"event: error\ndata: {json.dumps(err)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/agents/summarize")
async def summarize(
    req: SummarizeRequest,
    db: AsyncSession = Depends(get_db),
    service: GraphService = Depends(get_graph_service),
):
    return await service.summarize(db=db, conversation_id=req.conversation_id)
