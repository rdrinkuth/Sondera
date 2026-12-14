import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, SmallInteger, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import Outcome, Shelf, Visibility, pg_enum


class Entry(Base):
    """A user's relationship to an item: shelf, rating, outcome, and who can see it."""

    __tablename__ = "entries"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("items.id", ondelete="RESTRICT"))
    shelf: Mapped[Shelf] = mapped_column(pg_enum(Shelf, "shelf"), server_default=text("'queue'"))
    star_rating: Mapped[int | None] = mapped_column(SmallInteger)
    outcome: Mapped[Outcome | None] = mapped_column(pg_enum(Outcome, "outcome"))
    visibility: Mapped[Visibility] = mapped_column(
        pg_enum(Visibility, "visibility"), server_default=text("'private'")
    )
    added_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Kept fresh by the entries_set_updated_at trigger in the database.
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (
        CheckConstraint("star_rating BETWEEN 1 AND 5", name="entries_star_rating_check"),
        UniqueConstraint("user_id", "item_id", name="entries_user_id_item_id_key"),
        Index("entries_user_shelf_idx", "user_id", "shelf"),
        Index("entries_item_idx", "item_id"),
    )
