# backend/services/conversation_service.py
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.conversation import Conversation
from models.graph_state import GraphStateModel
from models.message import Message


async def upsert_conversation(
    db: AsyncSession, channel_id: str, team_id: uuid.UUID
) -> Conversation:
    """Return existing active conversation for channel, or create a new one."""
    result = await db.execute(
        select(Conversation)
        .where(Conversation.channel_id == channel_id, Conversation.team_id == team_id)
        .order_by(Conversation.started_at.desc())
        .limit(1)
    )
    conv = result.scalar_one_or_none()
    if conv:
        return conv

    conv = Conversation(
        id=uuid.uuid4(),
        channel_id=channel_id,
        team_id=team_id,
        status="active",
    )
    db.add(conv)
    await db.flush()
    return conv


async def save_message(
    db: AsyncSession,
    conversation_id: uuid.UUID,
    content: str,
    sender_type: str,
    agent_id: uuid.UUID | None = None,
    discord_user_id: str | None = None,
    metadata: dict | None = None,
) -> Message:
    """Persist a single message to the messages table."""
    msg = Message(
        id=uuid.uuid4(),
        conversation_id=conversation_id,
        sender_type=sender_type,
        agent_id=agent_id,
        discord_user_id=discord_user_id,
        content=content,
        metadata_=metadata or {},
    )
    db.add(msg)
    return msg


async def get_history(
    db: AsyncSession, conversation_id: uuid.UUID, limit: int = 20
) -> list[dict]:
    """Return the last `limit` messages as dicts for injection into GraphState."""
    result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.timestamp.desc())
        .limit(limit)
    )
    messages = list(reversed(result.scalars().all()))
    return [
        {
            "role": "user" if m.sender_type == "user" else m.metadata_.get("role", "agent"),
            "content": m.content,
            "sender": m.discord_user_id or m.metadata_.get("agent_name", "agent"),
            "metadata": m.metadata_,
        }
        for m in messages
    ]


async def save_graph_state(
    db: AsyncSession,
    conversation_id: uuid.UUID,
    run_id: str,
    graph_type: str,
    state_snapshot: dict,
    current_node: str,
    disagreement_detected: bool,
    phase: str,
) -> None:
    """Upsert the graph state snapshot for a given run_id."""
    result = await db.execute(
        select(GraphStateModel).where(GraphStateModel.run_id == run_id)
    )
    existing = result.scalar_one_or_none()

    if existing:
        existing.state_snapshot = state_snapshot
        existing.current_node = current_node
        existing.disagreement_detected = disagreement_detected
        existing.phase = phase
        existing.updated_at = datetime.utcnow()
    else:
        record = GraphStateModel(
            id=uuid.uuid4(),
            conversation_id=conversation_id,
            run_id=run_id,
            graph_type=graph_type,
            state_snapshot=state_snapshot,
            current_node=current_node,
            disagreement_detected=disagreement_detected,
            phase=phase,
        )
        db.add(record)


async def get_graph_state_by_run_id(
    db: AsyncSession, run_id: str
) -> GraphStateModel | None:
    """Fetch a graph state record by run_id."""
    result = await db.execute(
        select(GraphStateModel).where(GraphStateModel.run_id == run_id)
    )
    return result.scalar_one_or_none()
