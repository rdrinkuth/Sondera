"""Declarative base shared by all models."""

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    # Python type hint -> Postgres column type, so models match db/schema.sql
    # (TEXT not VARCHAR, TIMESTAMPTZ not TIMESTAMP).
    type_annotation_map = {
        str: Text(),
        datetime: DateTime(timezone=True),
        dict[str, Any]: JSONB(),
    }
