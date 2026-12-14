import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Index, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import ItemType, pg_enum


class Item(Base):
    """A piece of content, shared across users. source_text is never shown to others."""

    __tablename__ = "items"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    type: Mapped[ItemType] = mapped_column(pg_enum(ItemType, "item_type"))
    url: Mapped[str | None]
    external_id: Mapped[str | None]
    title: Mapped[str]
    creator: Mapped[str | None]
    thumbnail_url: Mapped[str | None]
    source_text: Mapped[str | None]
    # "metadata" is reserved by SQLAlchemy (Base.metadata), so the Python attribute
    # is metadata_ while the database column is still called "metadata".
    metadata_: Mapped[dict[str, Any]] = mapped_column(
        "metadata", server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (
        Index("items_url_key", "url", unique=True, postgresql_where=text("url IS NOT NULL")),
        Index(
            "items_type_external_key",
            "type",
            "external_id",
            unique=True,
            postgresql_where=text("external_id IS NOT NULL"),
        ),
    )
