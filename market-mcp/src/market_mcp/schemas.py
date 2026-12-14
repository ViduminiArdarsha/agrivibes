"""Contracts shared by the file reader and MCP responses."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Variety = Literal["Nadu", "Samba"]
Price = Annotated[float, Field(gt=0, allow_inf_nan=False, strict=True)]


class Source(BaseModel):
    source: str = Field(min_length=1)
    simulated: Literal[True]
    currency: Literal["LKR"]
    unit: Literal["kg"]


class Metadata(Source):
    current_week: Literal[6]


class Observation(BaseModel):
    variety: Variety
    week: int = Field(ge=1, le=6, strict=True)
    price: Price


class MarketPrice(Observation, Source):
    """Weekly quote and provenance."""


class GuaranteedPrice(Source):
    variety: Variety
    guaranteed_price: Price


class Dataset(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metadata: Metadata
    guaranteed_prices: dict[Variety, Price]
    market_prices: list[Observation] = Field(min_length=12, max_length=12)

    @model_validator(mode="after")
    def check_coverage(self) -> Self:
        if set(self.guaranteed_prices) != {"Nadu", "Samba"}:
            raise ValueError("Both simulated guaranteed prices are required")
        if len({(row.variety, row.week) for row in self.market_prices}) != 12:
            raise ValueError("Expected one price per variety and week")
        return self
