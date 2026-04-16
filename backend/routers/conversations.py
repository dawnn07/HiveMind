# backend/routers/conversations.py
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models.conversation import Conversation
from models.message import Message
from models.team import Team
from models.user import User
from routers.discord import post_message

router = APIRouter(prefix="/conversations", tags=["conversations"])


# ---------- Schemas ----------


class MessageOut(BaseModel):
    id: str
    sender_type: str
    sender: str | None
    content: str
    graph_node: str | None
    role: str | None
    timestamp: datetime


class ConversationHistoryOut(BaseModel):
    channel_id: str
    conversation_id: str
    team_id: str
    total_messages: int
    messages: list[MessageOut]


class ConversationSummary(BaseModel):
    id: str
    channel_id: str
    guild_id: str | None
    team_id: str
    team_name: str
    title: str | None
    status: str
    started_at: datetime
    bound_at: datetime | None
    ended_at: datetime | None
    message_count: int


class BindRequest(BaseModel):
    team_id: str
    channel_id: str
    guild_id: str
    title: str | None = None
    bound_by_discord_id: str | None = None  # optional — for attribution


# ---------- Helpers ----------


def _message_to_out(msg: Message) -> MessageOut:
    meta = msg.metadata_ or {}
    if msg.sender_type == "user":
        sender = msg.discord_user_id or "user"
        role = None
    else:
        sender = meta.get("agent_name") or meta.get("role", "agent")
        role = meta.get("role")
    return MessageOut(
        id=str(msg.id),
        sender_type=msg.sender_type,
        sender=sender,
        content=msg.content,
        graph_node=meta.get("graph_node") if msg.sender_type == "agent" else None,
        role=role,
        timestamp=msg.timestamp,
    )


async def _message_count(db: AsyncSession, conversation_id: uuid.UUID) -> int:
    result = await db.execute(
        select(func.count()).where(Message.conversation_id == conversation_id)
    )
    return result.scalar() or 0


# ---------- Binding ----------


@router.post("/bind", response_model=ConversationSummary, status_code=201)
async def bind_channel(req: BindRequest, db: AsyncSession = Depends(get_db)):
    """
    Bind a Discord channel to a team. Creates a new active conversation row.
    Enforces the '1 active conversation per channel' rule via the partial
    unique index on conversations(channel_id) WHERE status='active'.

    Also posts a welcome message in the channel via the Discord bot so users
    immediately see that the channel has been activated.
    """
    try:
        team_uuid = uuid.UUID(req.team_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid team_id")

    # Validate team
    team_result = await db.execute(select(Team).where(Team.id == team_uuid))
    team = team_result.scalar_one_or_none()
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")

    # Reject if this channel already has an active conversation
    existing_result = await db.execute(
        select(Conversation).where(
            Conversation.channel_id == req.channel_id,
            Conversation.status == "active",
        )
    )
    existing = existing_result.scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Channel {req.channel_id} already has an active conversation "
                f"bound to team {existing.team_id}. Unbind it first."
            ),
        )

    # Optional: attribute to a user
    bound_by = None
    if req.bound_by_discord_id:
        u = await db.execute(
            select(User).where(User.discord_id == req.bound_by_discord_id)
        )
        user = u.scalar_one_or_none()
        if user:
            bound_by = user.id

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    conv = Conversation(
        id=uuid.uuid4(),
        channel_id=req.channel_id,
        team_id=team_uuid,
        guild_id=req.guild_id,
        bound_by_user_id=bound_by,
        title=req.title or team.team_name,
        status="active",
        bound_at=now,
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)

    # Send welcome message (non-fatal if it fails — binding still stands)
    try:
        await post_message(
            req.channel_id,
            f"✅ **{team.team_name}** is now active in this channel. "
            f"Use `/discuss` or `/debate` here to start.",
        )
    except Exception as exc:
        # Log but don't fail — the binding itself is valid
        import logging
        logging.getLogger("conversations.bind").warning(
            "welcome message failed: %s", exc
        )

    return ConversationSummary(
        id=str(conv.id),
        channel_id=conv.channel_id,
        guild_id=conv.guild_id,
        team_id=str(conv.team_id),
        team_name=team.team_name,
        title=conv.title,
        status=conv.status,
        started_at=conv.started_at,
        bound_at=conv.bound_at,
        ended_at=conv.ended_at,
        message_count=0,
    )


@router.delete("/{conversation_id}/unbind", status_code=200)
async def unbind_conversation(conversation_id: str, db: AsyncSession = Depends(get_db)):
    """End an active conversation so the channel becomes free to bind again."""
    try:
        conv_uuid = uuid.UUID(conversation_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid conversation_id")

    result = await db.execute(select(Conversation).where(Conversation.id == conv_uuid))
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    conv.status = "ended"
    conv.ended_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await db.commit()
    return {"ok": True, "conversation_id": conversation_id, "status": "ended"}


# ---------- Listing ----------


@router.get("", response_model=list[ConversationSummary])
async def list_conversations(
    team_id: str | None = Query(default=None),
    status: str | None = Query(default=None, regex="^(active|ended)$"),
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List conversations with optional team/status filters. Used by the web browser."""
    stmt = select(Conversation, Team).join(Team, Team.id == Conversation.team_id)
    if team_id:
        try:
            stmt = stmt.where(Conversation.team_id == uuid.UUID(team_id))
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid team_id")
    if status:
        stmt = stmt.where(Conversation.status == status)
    stmt = stmt.order_by(Conversation.started_at.desc()).limit(limit)

    result = await db.execute(stmt)
    rows = result.all()

    summaries: list[ConversationSummary] = []
    for conv, team in rows:
        count = await _message_count(db, conv.id)
        summaries.append(
            ConversationSummary(
                id=str(conv.id),
                channel_id=conv.channel_id,
                guild_id=conv.guild_id,
                team_id=str(conv.team_id),
                team_name=team.team_name,
                title=conv.title or team.team_name,
                status=conv.status,
                started_at=conv.started_at,
                bound_at=conv.bound_at,
                ended_at=conv.ended_at,
                message_count=count,
            )
        )
    return summaries


# ---------- Lookup by channel (used by Discord bot) ----------


@router.get("/by-channel/{channel_id}", response_model=ConversationSummary)
async def get_by_channel(channel_id: str, db: AsyncSession = Depends(get_db)):
    """Used by the bot to resolve 'which team powers this channel right now'."""
    result = await db.execute(
        select(Conversation, Team)
        .join(Team, Team.id == Conversation.team_id)
        .where(
            Conversation.channel_id == channel_id,
            Conversation.status == "active",
        )
        .limit(1)
    )
    row = result.first()
    if not row:
        raise HTTPException(
            status_code=404, detail="No active conversation for this channel"
        )
    conv, team = row
    count = await _message_count(db, conv.id)
    return ConversationSummary(
        id=str(conv.id),
        channel_id=conv.channel_id,
        guild_id=conv.guild_id,
        team_id=str(conv.team_id),
        team_name=team.team_name,
        title=conv.title or team.team_name,
        status=conv.status,
        started_at=conv.started_at,
        bound_at=conv.bound_at,
        ended_at=conv.ended_at,
        message_count=count,
    )


# ---------- Messages by conversation id (web transcript viewer) ----------


@router.get("/id/{conversation_id}/messages", response_model=ConversationHistoryOut)
async def get_messages_by_conversation(
    conversation_id: str,
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """Full transcript for one conversation — used by the web conversation viewer."""
    try:
        conv_uuid = uuid.UUID(conversation_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid conversation_id")

    result = await db.execute(select(Conversation).where(Conversation.id == conv_uuid))
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    total = await _message_count(db, conv.id)
    msgs_result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.timestamp)
        .offset(offset)
        .limit(limit)
    )
    messages = list(msgs_result.scalars().all())

    return ConversationHistoryOut(
        channel_id=conv.channel_id,
        conversation_id=str(conv.id),
        team_id=str(conv.team_id),
        total_messages=total,
        messages=[_message_to_out(m) for m in messages],
    )


# ---------- Legacy channel-history endpoint (bot still uses this) ----------


@router.get("/{channel_id}", response_model=ConversationHistoryOut)
async def get_conversation_history(
    channel_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """Most recent conversation for a channel, with paginated messages."""
    result = await db.execute(
        select(Conversation)
        .where(Conversation.channel_id == channel_id)
        .order_by(Conversation.started_at.desc())
        .limit(1)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="No conversation found for this channel")

    total = await _message_count(db, conv.id)
    msgs_result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.timestamp)
        .offset(offset)
        .limit(limit)
    )
    messages = list(msgs_result.scalars().all())

    return ConversationHistoryOut(
        channel_id=channel_id,
        conversation_id=str(conv.id),
        team_id=str(conv.team_id),
        total_messages=total,
        messages=[_message_to_out(m) for m in messages],
    )
