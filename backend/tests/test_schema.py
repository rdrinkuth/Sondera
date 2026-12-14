"""Sanity checks that the migrated test DB has the tables and rules we rely on."""

import uuid

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Entry, Item, User
from app.models.enums import ItemType, Shelf, Visibility

EXPECTED_TABLES = {
    "users", "items", "entries", "reflections", "actions", "check_ins", "follows", "invites",
}


def test_all_tables_exist(db_session: Session) -> None:
    tables = set(inspect(db_session.connection()).get_table_names())
    assert EXPECTED_TABLES <= tables


def test_rls_enabled_on_every_table(db_session: Session) -> None:
    rows = db_session.execute(
        text("SELECT relname FROM pg_class WHERE relrowsecurity AND relkind = 'r'")
    ).scalars()
    assert EXPECTED_TABLES <= set(rows)


def _make_user(db: Session, username: str = "ryan_test") -> User:
    user = User(id=uuid.uuid4(), email=f"{username}@example.com", username=username, display_name="R")
    db.add(user)
    db.flush()
    return user


def test_entry_defaults_are_private_and_queued(db_session: Session) -> None:
    user = _make_user(db_session)
    item = Item(type=ItemType.book, title="Atomic Habits")
    db_session.add(item)
    db_session.flush()
    entry = Entry(user_id=user.id, item_id=item.id)
    db_session.add(entry)
    db_session.flush()
    db_session.refresh(entry)

    assert entry.visibility == Visibility.private
    assert entry.shelf == Shelf.queue
    assert item.metadata_ == {}


def test_username_format_is_enforced(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        _make_user(db_session, username="Bad Name!")


def test_email_is_unique_ignoring_case(db_session: Session) -> None:
    _make_user(db_session, username="first")
    db_session.add(User(id=uuid.uuid4(), email="FIRST@example.com", username="second", display_name="S"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_updated_at_trigger_fires(db_session: Session) -> None:
    user = _make_user(db_session)
    item = Item(type=ItemType.book, title="Deep Work")
    db_session.add(item)
    db_session.flush()
    entry = Entry(user_id=user.id, item_id=item.id)
    db_session.add(entry)
    db_session.flush()
    # The UPDATE tries to set an old updated_at; the BEFORE UPDATE trigger
    # should overwrite it with now().
    db_session.execute(
        text("UPDATE entries SET shelf = 'done', updated_at = '2000-01-01' WHERE id = :id"),
        {"id": entry.id},
    )
    updated_at_is_now = db_session.execute(
        text("SELECT updated_at = now() FROM entries WHERE id = :id"), {"id": entry.id}
    ).scalar_one()
    assert updated_at_is_now
