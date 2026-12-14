"""The signed-in user's own profile."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import CurrentClaims
from app.db import get_db
from app.models import User
from app.schemas.user import MeResponse, ProfileCreate

router = APIRouter(prefix="/me", tags=["me"])


@router.get("", response_model=MeResponse)
def get_me(claims: CurrentClaims, db: Annotated[Session, Depends(get_db)]) -> User:
    """Your profile. 404 means you're signed in but haven't set up a profile yet."""
    # The id comes from the verified token, never from the request, so you can only see yourself.
    user = db.get(User, claims.user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not set up")
    return user


# Which unique rule a failed INSERT broke -> what to tell the caller.
_CONFLICTS = {
    "users_pkey": "Profile already exists",
    "users_username_key": "Username is taken",
    "users_email_key": "Email is already in use",
}


@router.post("", response_model=MeResponse, status_code=status.HTTP_201_CREATED)
def create_me(
    body: ProfileCreate, claims: CurrentClaims, db: Annotated[Session, Depends(get_db)]
) -> User:
    """Set up your profile once after signing up: pick a username and display name."""
    if claims.email is None:
        # Email + password and magic-link logins always include an email.
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Your account has no email address")

    user = User(
        id=claims.user_id,  # from the verified token: you can only create your own profile
        email=claims.email,
        username=body.username,
        display_name=body.display_name,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        # Let the database's unique indexes decide, rather than checking first: a
        # check-then-insert can race when two requests arrive at the same moment.
        db.rollback()
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        if constraint in _CONFLICTS:
            raise HTTPException(status.HTTP_409_CONFLICT, _CONFLICTS[constraint]) from None
        raise
    db.refresh(user)
    return user
