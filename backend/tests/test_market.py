"""Real orchestrator and MCP adapter, with only the external models and services simulated."""

import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from langchain_core.messages import AIMessage

from agrivibe import main
from agrivibe.agents.market import build_market_agent
from agrivibe.agents.orchestrator.schemas import Intake
from agrivibe.config import Settings
from agrivibe.core.mcp import load_market
from agrivibe.service.chatting import ChatService
from evals.harness import deterministic_checks, load_items
from evals.run_evals import Runner
from tests.fakes import load_fake_fieldsat, load_fake_market
from tests.test_chat import FIELD_STATE, calls, chat, use_orchestrator
from tests.test_clarification import script, turn


def price(variety=None, kind="quote", intent="market_price"):
    return Intake(intent=intent, variety=variety, market_kind=kind, field=None, problem=None, own_field=False)


def setup_market(vector_store, *steps, offline=False, broken=False, **responses):
    market = None if offline else asyncio.run(load_fake_market(broken))
    return use_orchestrator(
        vector_store,
        extractor=script(*steps),
        market_agent=build_market_agent(market),
        settings=Settings(_env_file=None, moderation=False),
        **responses,
    )


@pytest.mark.parametrize(
    "question,variety,kind,expected",
    [
        ("What was the price of Nadu rice last week?", "Nadu", "quote", "Week 5 LKR 123/kg"),
        ("Samba price?", "Samba", "quote", "Week 6 LKR 142/kg"),
        ("Guaranteed price of Samba?", "Samba", "guaranteed", "guaranteed price LKR 120/kg"),
        ("Compare Nadu with its guarantee", "Nadu", "comparison", "LKR 15/kg higher"),
        ("Samba change since last week?", "Samba", "trend", "LKR 2/kg higher"),
        ("Nadu Week 10 price?", "Nadu", "quote", "Future prices"),
        ("Keeri Samba price?", "Samba", "quote", "unavailable"),
        ("Nadu next week?", "Nadu", "future", "Future prices"),
    ],
)
def test_quotes(client, vector_store, question, variety, kind, expected):
    setup_market(vector_store, price(variety, kind))
    response = chat(client, question)
    assert response["tools_called"] == ["ask_market_agent"]
    assert expected in response["answer"]
    assert not response["answer"].startswith("Simulated market data.")
    if response["findings"]["market"]["data"]:
        assert response["findings"]["market"]["data"]["simulated"] is True
    assert response["answer"] == response["findings"]["market"]["summary"]


def test_clarification(client, vector_store):
    setup_market(vector_store, price(), price("Samba", intent="reply"))
    first = chat(client, "What was the rice price last week?")
    assert "variety" in first["answer"] and not first["tools_called"]
    second = chat(client, "Samba", thread_id=first["thread_id"])
    assert second["answer"] == "Samba Week 5 LKR 140/kg."


@pytest.mark.parametrize("clarify", [True, False])
def test_sell(client, vector_store, clarify):
    steps = (
        [price("Nadu", intent="sell_decision"), turn("reply", "Minneriya")]
        if clarify
        else [turn("sell_decision", "Minneriya")]
    )
    _, models = setup_market(
        vector_store,
        *steps,
        weather=FIELD_STATE["weather"],
        advisory=[AIMessage(content="Check weather and buyer offers. Future prices are uncertain.")],
    )
    if clarify:
        first = chat(client, "Should I sell my Nadu harvest?")
        assert "Which field" in first["answer"]
        reply = chat(client, "Minneriya", thread_id=first["thread_id"])
    else:
        reply = chat(client, "Should I sell my harvest now or wait two weeks? My field is Minneriya.")
    assert reply["tools_called"] == ["save_requirements", "ask_market_agent", "ask_weather_agent", "ask_advisory_agent"]
    assert set(reply["findings"]) == {"market", "weather"}
    evidence = models["advisory"].received[0][-1].text
    assert "Nadu" in evidence and "125/kg" in evidence and "weather" in evidence
    assert ("Samba" in evidence) == (not clarify)


@pytest.mark.parametrize("offline", [True, False])
def test_outage(client, vector_store, offline):
    setup_market(vector_store, price("Nadu"), offline=offline, broken=True)
    reply = chat(client, "Current Nadu price?")
    assert "unavailable" in reply["answer"] and "LKR" not in reply["answer"]
    assert not reply["findings"]["market"]["data"]


def test_optional_startup(caplog):
    assert asyncio.run(load_market("http://127.0.0.1:9/mcp")) is None
    assert "Continuing without prices" in caplog.text
    assert "uv run market-mcp" in caplog.text


@pytest.mark.parametrize("online", [True, False])
def test_market_discovery_at_startup(monkeypatch, capsys, online):
    settings = Settings(_env_file=None, market_mcp_url="http://localhost:9002/mcp")
    fieldsat = asyncio.run(load_fake_fieldsat())
    market = asyncio.run(load_fake_market()) if online else None
    discover = AsyncMock(return_value=market)
    build = Mock()
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    monkeypatch.setattr(main, "load_fieldsat", AsyncMock(return_value=fieldsat))
    monkeypatch.setattr(main, "load_market", discover)
    monkeypatch.setattr(main, "build_chat_service", build)

    async def start():
        app = FastAPI()
        async with main.lifespan(app):
            assert app.state.chat_service is build.return_value

    asyncio.run(start())
    discover.assert_awaited_once_with(settings.market_mcp_url)
    build.assert_called_once_with(settings, fieldsat, market)
    output = capsys.readouterr().out
    assert "FieldSat tools:" in output
    assert ("Market MCP tools: get_market_price, get_guaranteed_price" in output) == online


@pytest.mark.parametrize("item", load_items("market"), ids=lambda item: item.id)
def test_market_golden_trajectories(vector_store, item):
    """Exercise the golden inputs and deterministic checks independently of paid model scoring."""
    steps = {
        "market-last-week": [price("Nadu")],
        "market-sell": [turn("sell_decision", "Minneriya")],
        "market-unrelated": [turn("knowledge", "Minneriya", own=False)],
        "market-offline": [price("Nadu")],
        "market-guaranteed": [price("Samba", "guaranteed")],
        "market-comparison": [price("Nadu", "comparison")],
        "market-unknown": [price("Keeri Samba")],
        "market-clarify": [price(), price("Samba", intent="reply")],
    }
    agent, models = setup_market(
        vector_store,
        *steps[item.id],
        offline=item.market_offline,
        weather=FIELD_STATE["weather"],
        advisory=[AIMessage(content="Review buyer offers and forecast rain. Future prices are uncertain.")],
        orchestrator=[calls(("ask_knowledge_agent", {"question": item.input})), AIMessage(content="No guide found.")],
        knowledge=[calls(("CitedAnswer", {"found": False, "sentences": []}))],
    )
    runner = Runner(ChatService(agent), None, None)
    if item.market_offline:
        runner.offline_service = runner.service
        runner.service = None
    output = asyncio.run(runner.answer(item, "offline-test"))
    checks = deterministic_checks(item, output["answer"], output["tools"])
    assert all(ok for ok, _ in checks.values()), checks
    if item.id == "market-unrelated":
        assert models["orchestrator"].bound_names == ["ask_knowledge_agent"]


def test_market_evaluation_coverage():
    items = load_items("market")
    assert len(items) == 8
    assert [i.id for i in items if i.market_offline] == ["market-offline"]
