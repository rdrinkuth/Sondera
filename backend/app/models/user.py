import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, Index, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class User(Base):
    """App profile. id = the Supabase auth user id (JWT "sub"); no password here."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    email: Mapped[str]
    username: Mapped[str]
    display_name: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (
        CheckConstraint("username ~ '^[a-z0-9_]{3,30}$'", name="username_format"),
        Index("users_email_key", text("lower(email)"), unique=True),
        Index("users_username_key", "username", unique=True),
    )
