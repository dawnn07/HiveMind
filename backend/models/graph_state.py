import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class GraphStateModel(Base):
    __tablename__ = "graph_states"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id"), nullable=False
    )
    run_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    graph_type: Mapped[str] = mapped_column(String(50), nullable=False)
    state_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    current_node: Mapped[str] = mapped_column(String(50), nullable=False)
    disagreement_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    phase: Mapped[str] = mapped_column(String(30), nullable=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )
