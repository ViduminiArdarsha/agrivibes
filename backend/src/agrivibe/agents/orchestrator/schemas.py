"""Structured extraction for a single farmer message."""

from typing import Literal

from pydantic import BaseModel


class Intake(BaseModel):
    """Values must be exact excerpts from this turn, or null when absent."""

    intent: Literal["knowledge", "field_state", "decision", "field_update", "reply", "other"]
    field: str | None
    own_field: bool
    problem: str | None
