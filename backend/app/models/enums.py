"""Python enums mirroring the Postgres ENUM types in db/schema.sql."""

import enum

from sqlalchemy import Enum


class ItemType(enum.StrEnum):
    youtube = "youtube"
    article = "article"
    book = "book"


class Shelf(enum.StrEnum):
    queue = "queue"
    in_progress = "in_progress"
    done = "done"


class Outcome(enum.StrEnum):
    tried = "tried"
    stuck = "stuck"
    dropped = "dropped"


class Visibility(enum.StrEnum):
    private = "private"
    friends = "friends"


class ActionStatus(enum.StrEnum):
    suggested = "suggested"
    committed = "committed"
    done = "done"
    skipped = "skipped"


class ActionFeedback(enum.StrEnum):
    good = "good"
    too_vague = "too_vague"
    not_relevant = "not_relevant"


class CheckinResponse(enum.StrEnum):
    done = "done"
    not_yet = "not_yet"
    skipped = "skipped"


def pg_enum(py_enum: type[enum.Enum], name: str) -> Enum:
    """Map a Python enum to an existing Postgres ENUM type, storing .value strings."""
    return Enum(
        py_enum,
        name=name,
        values_callable=lambda e: [m.value for m in e],
        create_type=False,  # the migration creates the types
    )
