import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agents.prompts import DEFAULT_AGENTS
from database import get_db
from models.agent import Agent
from models.team import Team
from models.user import User

router = APIRouter(prefix="/teams", tags=["teams"])


class CreateTeamRequest(BaseModel):
    team_name: str
    discord_id: str
    username: str


class AgentOut(BaseModel):
    id: str
    role: str
    name: str
    display_order: int
    is_decider: bool


class CreateTeamResponse(BaseModel):
    team_id: str
    team_name: str
    agents: list[AgentOut]
    created_at: datetime


class TeamSummary(BaseModel):
    team_id: str
    team_name: str
    created_at: datetime


class TeamDetail(BaseModel):
    id: str
    team_name: str
    description: str | None = None
    is_active: bool
    created_at: datetime
    agents: list[AgentOut]


class TeamUpdate(BaseModel):
    team_name: str | None = None
    description: str | None = None
    is_active: bool | None = None


@router.get("/{team_id}", response_model=TeamDetail)
async def get_team(team_id: str, db: AsyncSession = Depends(get_db)):
    """Full team detail including its agents — used by the web team detail page."""
    try:
        team_uuid = uuid.UUID(team_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid team_id")

    result = await db.execute(select(Team).where(Team.id == team_uuid))
    team = result.scalar_one_or_none()
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")

    agents_result = await db.execute(
        select(Agent).where(Agent.team_id == team_uuid).order_by(Agent.display_order.asc())
    )
    agents = list(agents_result.scalars().all())

    return TeamDetail(
        id=str(team.id),
        team_name=team.team_name,
        description=team.description,
        is_active=team.is_active,
        created_at=team.created_at or datetime.now(timezone.utc),
        agents=[AgentOut(id=str(a.id), role=a.role, name=a.name, display_order=a.display_order, is_decider=a.is_decider) for a in agents],
    )


@router.patch("/{team_id}", response_model=TeamDetail)
async def update_team(
    team_id: str, patch: TeamUpdate, db: AsyncSession = Depends(get_db)
):
    try:
        team_uuid = uuid.UUID(team_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid team_id")

    result = await db.execute(select(Team).where(Team.id == team_uuid))
    team = result.scalar_one_or_none()
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")

    data = patch.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(team, key, value)
    await db.commit()
    await db.refresh(team)

    agents_result = await db.execute(
        select(Agent).where(Agent.team_id == team_uuid).order_by(Agent.display_order.asc())
    )
    agents = list(agents_result.scalars().all())
    return TeamDetail(
        id=str(team.id),
        team_name=team.team_name,
        description=team.description,
        is_active=team.is_active,
        created_at=team.created_at or datetime.now(timezone.utc),
        agents=[AgentOut(id=str(a.id), role=a.role, name=a.name, display_order=a.display_order, is_decider=a.is_decider) for a in agents],
    )


@router.get("/by-discord/{discord_id}", response_model=list[TeamSummary])
async def teams_by_discord(discord_id: str, db: AsyncSession = Depends(get_db)):
    """
    Return all teams owned by a given Discord user, most-recent first.
    Used by the bot to auto-fill team_id on /discuss, /debate, /ask.
    """
    result = await db.execute(select(User).where(User.discord_id == discord_id))
    user = result.scalar_one_or_none()
    if not user:
        return []

    teams_result = await db.execute(
        select(Team).where(Team.user_id == user.id, Team.is_active == True)  # noqa: E712
        .order_by(Team.created_at.desc())
    )
    teams = list(teams_result.scalars().all())
    return [
        TeamSummary(
            team_id=str(t.id),
            team_name=t.team_name,
            created_at=t.created_at or datetime.now(timezone.utc),
        )
        for t in teams
    ]


@router.post("/create", response_model=CreateTeamResponse, status_code=201)
async def create_team(req: CreateTeamRequest, db: AsyncSession = Depends(get_db)):
    # Upsert user by discord_id
    result = await db.execute(select(User).where(User.discord_id == req.discord_id))
    user = result.scalar_one_or_none()

    if not user:
        user = User(
            id=uuid.uuid4(),
            discord_id=req.discord_id,
            username=req.username,
        )
        db.add(user)
        await db.flush()

    # Check for duplicate team name for this user
    existing = await db.execute(
        select(Team).where(Team.user_id == user.id, Team.team_name == req.team_name)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Team with this name already exists for user")

    # Create team
    team = Team(
        id=uuid.uuid4(),
        user_id=user.id,
        team_name=req.team_name,
    )
    db.add(team)
    await db.flush()

    # Seed default agents
    agent_records = []
    for agent_def in DEFAULT_AGENTS:
        agent = Agent(
            id=uuid.uuid4(),
            team_id=team.id,
            role=agent_def["role"],
            name=agent_def["name"],
            description=agent_def["description"],
            system_prompt=agent_def["system_prompt"],
            display_order=agent_def.get("display_order", 0),
            is_decider=agent_def.get("is_decider", False),
        )
        db.add(agent)
        agent_records.append(agent)

    await db.commit()

    return CreateTeamResponse(
        team_id=str(team.id),
        team_name=team.team_name,
        agents=[AgentOut(id=str(a.id), role=a.role, name=a.name, display_order=a.display_order, is_decider=a.is_decider) for a in agent_records],
        created_at=team.created_at or datetime.now(timezone.utc),
    )
