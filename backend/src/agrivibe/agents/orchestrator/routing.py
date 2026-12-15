"""Use the standard orchestrator tool loop with a fixed route for the two market intents."""

from uuid import uuid4

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage


def delegate(*steps: tuple[str, dict]) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": uuid4().hex} for name, args in steps])


class MarketRoute(AgentMiddleware):
    """Keep prices grounded and issue independent market and weather calls together."""

    async def awrap_model_call(self, request, handler):
        state = request.state
        active = state.get("request_context") or {}
        intent = active.get("intent")
        if intent not in {"market_price", "sell_decision"}:
            # Other requests use the original specialist set.
            tools = [tool for tool in request.tools if getattr(tool, "name", "") != "ask_market_agent"]
            if intent == "decision" and not state.get("requirements"):
                return await handler(request.override(tools=tools, tool_choice="save_requirements"))
            if intent == "knowledge":
                # A place in a guide question does not require a new field workflow.
                tools = [tool for tool in tools if getattr(tool, "name", "") == "ask_knowledge_agent"]
            return await handler(request.override(tools=tools))

        findings = state.get("findings", {})
        market = ("ask_market_agent", {"question": active["question"]})
        if intent == "market_price":
            if "market" in findings:
                return AIMessage(content=findings["market"]["summary"])
            return delegate(market)

        if not state.get("requirements"):
            return delegate(
                (
                    "save_requirements",
                    {
                        "field_id": active["field_id"],
                        "crop": "paddy",
                        "problem": active["question"],
                        "timeframe": "now and the proposed delay",
                    },
                )
            )
        if not findings:
            return delegate(market, ("ask_weather_agent", {"task": "Recent and forecast rain for harvest timing"}))
        if "market" not in findings or "weather" not in findings:
            return AIMessage(content="I could not gather both market and weather evidence. Please try again.")
        return delegate(("ask_advisory_agent", {"decision": active["question"]}))
