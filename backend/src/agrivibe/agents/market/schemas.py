"""Validate the evidence that can reach a farmer."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

Amount = Annotated[float, Field(gt=0, allow_inf_nan=False, strict=True)]


class Evidence(BaseModel):
    variety: Literal["Nadu", "Samba"]
    currency: Literal["LKR"]
    unit: Literal["kg"]
    simulated: Literal[True]
    source: str = Field(min_length=1)


class Weekly(Evidence):
    week: int = Field(ge=1, le=6, strict=True)
    price: Amount


class Guaranteed(Evidence):
    guaranteed_price: Amount
