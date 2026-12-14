import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import ActionFeedback, ActionStatus, pg_enum


class Action(Base):
    """An if-then action: AI-suggested, then committed to by the user."""

    __tablename__ = "actions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    entry_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"))
    if_then_text: Mapped[str]
    backup_plan: Mapped[str | None]
    status: Mapped[ActionStatus] = mapped_column(
        pg_enum(ActionStatus, "action_status"), server_default=text("'suggested'")
    )
    feedback: Mapped[ActionFeedback | None] = mapped_column(pg_enum(ActionFeedback, "action_feedback"))
    committed_at: Mapped[datetime | None]
    due_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (
        CheckConstraint("status <> 'committed' OR due_at IS NOT NULL", name="committed_has_due"),
        Index("actions_entry_idx", "entry_id"),
        Index("actions_open_due_idx", "due_at", postgresql_where=text("status = 'committed'")),
    )
