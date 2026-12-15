"""Structured extraction for a single farmer message."""

from typing import Literal

from pydantic import BaseModel


class Intake(BaseModel):
    """Values must be exact excerpts from this turn, or null when absent."""

    intent: Literal["knowledge", "field_state", "decision", "field_update", "reply", "other", "market_price", "sell_decision"]
    field: str | None
    own_field: bool
    problem: str | None
    variety: str | None = None
    week: str | None = None
    market_kind: Literal["quote", "comparison", "trend", "guaranteed", "future"] = "quote"
    both_varieties: bool = False
