import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Reflection(Base):
    """One short reflection per entry, plus an optional AI follow-up Q&A."""

    __tablename__ = "reflections"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    entry_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"))
    prompt: Mapped[str]
    text: Mapped[str]
    followup_question: Mapped[str | None]
    followup_answer: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (
        UniqueConstraint("entry_id", name="reflections_entry_id_key"),
        CheckConstraint("char_length(text) BETWEEN 1 AND 600", name="reflections_text_check"),
    )
