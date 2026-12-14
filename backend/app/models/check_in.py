import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import CheckinResponse, pg_enum


class CheckIn(Base):
    """An emailed check-in for a committed action. token powers one-click links."""

    __tablename__ = "check_ins"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    action_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("actions.id", ondelete="CASCADE"))
    token: Mapped[str]
    sent_at: Mapped[datetime | None]
    responded_at: Mapped[datetime | None]
    response: Mapped[CheckinResponse | None] = mapped_column(pg_enum(CheckinResponse, "checkin_response"))
    note: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (
        UniqueConstraint("token", name="check_ins_token_key"),
        Index("check_ins_action_idx", "action_id"),
        Index("check_ins_pending_idx", "sent_at", postgresql_where=text("responded_at IS NULL")),
    )
