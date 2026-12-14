"""Request/response shapes for the current user's profile."""

import re
import unicodedata
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator


class MeResponse(BaseModel):
    """What GET /me returns. Only the caller's own data, so email is fine to include."""

    model_config = ConfigDict(from_attributes=True)  # build straight from a User model

    id: uuid.UUID
    email: str
    username: str
    display_name: str
    created_at: datetime


# Same rule as the username_format CHECK in db/schema.sql. fullmatch (not match + "$")
# so a trailing newline can't sneak through.
USERNAME_RE = re.compile(r"[a-z0-9_]{3,30}")
DISPLAY_NAME_MAX = 50
# Right-to-left / isolate overrides can make a name render as something else (spoofing).
_BIDI_CONTROLS = {chr(c) for c in (*range(0x202A, 0x202F), *range(0x2066, 0x206A))}


class ProfileCreate(BaseModel):
    """Body for POST /me. id and email are deliberately absent: they come from the token."""

    model_config = ConfigDict(extra="forbid")  # unknown fields (like "id") -> 422

    username: str
    display_name: str

    @field_validator("username")
    @classmethod
    def _check_username(cls, value: str) -> str:
        value = value.strip().lower()
        if not USERNAME_RE.fullmatch(value):
            raise ValueError("3-30 characters: lowercase letters, numbers, underscores")
        return value

    @field_validator("display_name")
    @classmethod
    def _check_display_name(cls, value: str) -> str:
        value = value.strip()
        if not 1 <= len(value) <= DISPLAY_NAME_MAX:
            raise ValueError(f"Must be 1-{DISPLAY_NAME_MAX} characters")
        # Category "C*" = control/unassigned/private-use characters (Cf is allowed so
        # emoji with zero-width joiners still work, minus the bidi overrides above).
        for ch in value:
            if ch in _BIDI_CONTROLS or (unicodedata.category(ch).startswith("C") and unicodedata.category(ch) != "Cf"):
                raise ValueError("Contains invalid characters")
        return value
