"""Read-only MCP tools for the simulated six-week market."""

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from market_mcp.schemas import Dataset, GuaranteedPrice, MarketPrice, Variety


def register_tools(server: FastMCP, dataset: Dataset) -> None:
    source = dataset.metadata.model_dump(exclude={"current_week"})
    current = dataset.metadata.current_week
    weeks = {f"week {n}": n for n in range(1, current + 1)}
    weeks.update({"current week": current, "this week": current, "last week": current - 1})

    def match_variety(value: str) -> Variety:
        for variety in dataset.guaranteed_prices:
            if variety.casefold() == value.strip().casefold():
                return variety
        raise ToolError("Variety unavailable. Choose Nadu or Samba.")

    @server.tool
    def get_market_price(variety: str, week: str) -> MarketPrice:
        """Look up simulated Nadu or Samba prices for Week 1–6, current week, this week or last week."""
        name = match_variety(variety)
        number = weeks.get(week.casefold().strip())
        if number is None:
            raise ToolError("Only Week 1 through Week 6 are available. Future prices are unknown.")
        row = next(r for r in dataset.market_prices if r.variety == name and r.week == number)
        return MarketPrice(**row.model_dump(), **source)

    @server.tool
    def get_guaranteed_price(variety: str) -> GuaranteedPrice:
        """Look up the simulated guaranteed price for Nadu or Samba."""
        name = match_variety(variety)
        return GuaranteedPrice(variety=name, guaranteed_price=dataset.guaranteed_prices[name], **source)
