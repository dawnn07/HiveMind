# backend/routers/agents.py
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models.agent import Agent

router = APIRouter(prefix="/agents", tags=["agents"])


class AgentResponse(BaseModel):
    id: str
    team_id: str
    role: str
    name: str
    description: str
    personality: str | None
    system_prompt: str | None
    is_active: bool
    display_order: int
    is_decider: bool
    created_at: datetime


class AgentUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    personality: str | None = None
    system_prompt: str | None = None
    is_active: bool | None = None
    display_order: int | None = None
    is_decider: bool | None = None


class AgentCreate(BaseModel):
    team_id: str
    role: str
    name: str
    description: str | None = None
    personality: str | None = None
    system_prompt: str
    display_order: int = 0
    is_decider: bool = False


def _to_response(a: Agent) -> AgentResponse:
    return AgentResponse(
        id=str(a.id),
        team_id=str(a.team_id),
        role=a.role,
        name=a.name,
        description=a.description,
        personality=a.personality,
        system_prompt=a.system_prompt,
        is_active=a.is_active,
        display_order=a.display_order,
        is_decider=a.is_decider,
        created_at=a.created_at,
    )


@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(agent_id: str, db: AsyncSession = Depends(get_db)):
    try:
        agent_uuid = uuid.UUID(agent_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid agent_id")

    result = await db.execute(select(Agent).where(Agent.id == agent_uuid))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return _to_response(agent)


@router.patch("/{agent_id}", response_model=AgentResponse)
async def update_agent(
    agent_id: str, patch: AgentUpdate, db: AsyncSession = Depends(get_db)
):
    """Update any subset of editable fields on an agent. Used by the web agent editor."""
    try:
        agent_uuid = uuid.UUID(agent_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid agent_id")

    result = await db.execute(select(Agent).where(Agent.id == agent_uuid))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    data = patch.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(agent, key, value)

    await db.commit()
    await db.refresh(agent)
    return _to_response(agent)


@router.post("", response_model=AgentResponse, status_code=201)
async def create_agent(req: AgentCreate, db: AsyncSession = Depends(get_db)):
    """Add a custom agent to an existing team."""
    try:
        team_uuid = uuid.UUID(req.team_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid team_id")

    agent = Agent(
        id=uuid.uuid4(),
        team_id=team_uuid,
        role=req.role,
        name=req.name,
        description=req.description or "",
        personality=req.personality,
        system_prompt=req.system_prompt,
        display_order=req.display_order,
        is_decider=req.is_decider,
        is_active=True,
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return _to_response(agent)


@router.delete("/{agent_id}", status_code=200)
async def delete_agent(agent_id: str, db: AsyncSession = Depends(get_db)):
    """Remove an agent from its team. The team can be left without that role."""
    try:
        agent_uuid = uuid.UUID(agent_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid agent_id")

    result = await db.execute(select(Agent).where(Agent.id == agent_uuid))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    await db.delete(agent)
    await db.commit()
    return {"ok": True, "agent_id": agent_id}
