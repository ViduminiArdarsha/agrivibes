"""Market specialist. Use structured intake once, then compute quotes from MCP evidence."""

import logging
from uuid import uuid4

from langchain_core.runnables import RunnableLambda

from agrivibe.agents.market.schemas import Guaranteed, Weekly
from agrivibe.core.mcp import Market

logger = logging.getLogger(__name__)
UNAVAILABLE = "Market price information is currently unavailable. Please try again later."
WEEKS = {f"week {n}": n for n in range(1, 7)} | {"current week": 6, "this week": 6, "last week": 5}


def report(rows: list[Weekly | Guaranteed]) -> tuple[str, dict]:
    """All rows belong to one variety, in comparison order."""
    parts = []
    data = {"quotes": [row.model_dump() for row in rows]}
    for row in rows:
        if isinstance(row, Weekly):
            parts.append(f"Week {row.week} LKR {row.price:g}/kg")
        else:
            parts.append(f"guaranteed price LKR {row.guaranteed_price:g}/kg")
    if len(rows) > 1:
        first, last = rows
        assert isinstance(last, Weekly)
        baseline = first.price if isinstance(first, Weekly) else first.guaranteed_price
        change = round(last.price - baseline, 6)
        data["difference"] = change
        direction = "higher" if change > 0 else "lower"
        parts.append(f"LKR {abs(change):g}/kg {direction}" if change else "unchanged")
    return f"{rows[0].variety} " + ", ".join(parts) + ".", data


def build_market_agent(market: Market | None):
    """Build a stateless LangChain specialist with access to the two discovered price tools."""
    tools = {tool.name: tool for tool in market.tools} if market else {}

    async def quote(variety: str, week: str | None):
        name = "get_market_price" if week else "get_guaranteed_price"
        args = {"variety": variety}
        if week:
            args["week"] = week
        result = await tools[name].ainvoke({"type": "tool_call", "name": name, "id": uuid4().hex, "args": args})
        payload = result.artifact["structured_content"]
        row = Weekly.model_validate(payload) if week else Guaranteed.model_validate(payload)
        if row.variety != variety or (isinstance(row, Weekly) and row.week != WEEKS[week]):
            raise ValueError("Mismatched market evidence")
        return row

    async def run(request: dict) -> dict:
        if not market:
            return {"summary": UNAVAILABLE, "data": {}}
        selling = request["intent"] == "sell_decision"
        kind = "trend" if selling else request["market_kind"]
        variety = request.get("variety")
        varieties = ["Nadu", "Samba"] if request.get("both_varieties") or not variety else [variety.title()]
        if any(name not in {"Nadu", "Samba"} for name in varieties):
            return {"summary": "That variety is unavailable. The simulated dataset covers Nadu and Samba.", "data": {}}
        week = (request.get("week") or "current week").lower()
        if kind == "future" or (not selling and week not in WEEKS):
            return {"summary": "Only simulated Weeks 1–6 are available. Future prices are unknown.", "data": {}}
        lookups = {
            "quote": [week],
            "guaranteed": [None],
            "comparison": [None, week],
            "trend": ["last week" if selling or WEEKS.get(week) == 6 else week, "current week"],
        }
        lines, evidence = [], {}
        try:
            for name in varieties:
                rows = [await quote(name, period) for period in lookups[kind]]
                line, evidence[name] = report(rows)
                lines.append(line)
        except Exception as error:  # noqa: BLE001 - isolate transport and tool validation failures
            logger.warning("Market lookup failed (%s)", type(error).__name__)
            return {"summary": UNAVAILABLE, "data": {}}
        return {
            "summary": " ".join(lines),
            "data": {"simulated": True, "varieties": evidence},
        }

    return RunnableLambda(run, name="market_agent")
