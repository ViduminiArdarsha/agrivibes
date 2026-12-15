"""Exercise real chat middleware, checkpoints, MCP lookups and routes with scripted model outputs."""

import asyncio
import json

import pytest
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from langgraph.store.memory import InMemoryStore

from agrivibe.agents.orchestrator.schemas import Intake
from agrivibe.config import Settings
from agrivibe.service.chatting import ChatService
from agrivibe.service.fields import read_farm, resolve_field
from evals.harness import load_items
from evals.run_evals import Runner
from tests.fakes import load_fake_fieldsat
from tests.test_chat import FIELD_STATE, MINNERIYA, REQUIREMENTS, calls, chat, use_orchestrator


def turn(intent, field=None, problem=None, own=True):
    return Intake(intent=intent, field=field, own_field=own, problem=problem)


def script(*steps):
    replies = iter(steps)

    def extract(messages):
        assert "latest" in json.loads(messages[-1][1])
        return next(replies)

    return RunnableLambda(extract)


@pytest.mark.parametrize("field_id", ["SL-PADDY-INJECT", "SL-PADDY-KALA-WEWA"])
@pytest.mark.parametrize("intent", ["decision", "knowledge"])
def test_explicit_id_survives_missing_extraction(client, vector_store, field_id, intent):
    requirements = {**REQUIREMENTS, "field_id": field_id, "problem": "fertilise", "timeframe": "this week"}
    use_orchestrator(
        vector_store,
        extractor=script(turn(intent, own=False)),
        orchestrator=[calls(("save_requirements", requirements)), AIMessage(content="Checking field.")],
    )
    response = chat(client, f"Should I fertilise {field_id} this week?")
    assert response["requirements"] == requirements


def test_fertilising_decision_after_field_question(client, vector_store):
    requirements = {**REQUIREMENTS, "field_id": "SL-PADDY-SAT-FAIL", "problem": "fertilise"}
    use_orchestrator(
        vector_store,
        extractor=script(turn("knowledge", own=False)),
        orchestrator=[calls(("save_requirements", requirements)), AIMessage(content="Checking field.")],
    )
    response = chat(client, "Is SL-PADDY-SAT-FAIL healthy? Should I fertilise it this week?")
    assert response["requirements"] == requirements


def test_unrecognised_explicit_id_does_not_use_saved_field(client, vector_store):
    use_orchestrator(vector_store, extractor=script(
        turn("field_update", "Minneriya"), turn("decision", problem="fertilise"),
    ))
    chat(client, "My field is Minneriya")
    response = chat(client, "Should I fertilise SL-PADDY-UNKNOWN this week?")
    assert "registered field" in response["answer"]


@pytest.mark.parametrize("intent", ["knowledge", "other", "reply"])
def test_bare_spray_question_requires_clarification_despite_misclassification(client, vector_store, intent):
    _, models = use_orchestrator(
        vector_store,
        extractor=script(turn(intent, problem="spray"), turn("reply", "Minneriya")),
        orchestrator=[AIMessage(content="Unexpected answer")],
    )
    first = chat(client, "Should I spray?")
    assert first["status"] == "needs_clarification"
    assert first["answer"] == "Which field is this about?"
    assert first["tools_called"] == []
    second = chat(client, "Minneriya", thread_id=first["thread_id"])
    assert second["status"] == "needs_clarification"
    assert "problem" in second["answer"]
    assert all(model.calls == 0 for model in models.values())


def test_saved_field_and_thread_isolation(client, vector_store):
    use_orchestrator(vector_store, extractor=script(
        turn("field_update", "Minneriya"), turn("decision"), turn("decision"),
    ))
    first = chat(client, "My field is Minneriya", user_id="alice")
    thread = first["thread_id"]
    assert client.post("/chat", json={"user_id": "bob", "thread_id": thread, "message": "Hi"}).status_code == 404
    assert "Which field" in chat(client, "Should I spray?", "bob")["answer"]
    assert "problem" in chat(client, "Should I spray?", "alice")["answer"]


def test_three_turn_decision(client, vector_store):
    _, models = use_orchestrator(
        vector_store,
        extractor=script(turn("decision"), turn("reply", "Minneriya"), turn("reply", problem="Leaf blast")),
        orchestrator=[
            calls(("save_requirements", {**REQUIREMENTS, "problem": "Leaf blast"})),
            calls(("ask_farm_context_agent", {"task": "Stress"}), ("ask_weather_agent", {"task": "Rain"}),
                  ("ask_knowledge_agent", {"question": "Leaf blast?"})),
            calls(("ask_advisory_agent", {"decision": "Should I spray?"})),
        ],
        farm_context=FIELD_STATE["farm_context"], weather=FIELD_STATE["weather"],
        knowledge=[calls(("CitedAnswer", {"found": False, "sentences": []}))],
        advisory=[AIMessage(content="The guide does not cover this.")],
    )
    first = chat(client, "Should I spray?")
    thread = first["thread_id"]
    second = chat(client, "Minneriya", thread_id=thread)
    assert first["answer"] == "Which field is this about?"
    assert "problem" in second["answer"]
    for response in (first, second):
        assert response["status"] == "needs_clarification"
        assert response["tools_called"] == [] and response["findings"] == {}
    assert all(model.calls == 0 for model in models.values())
    final = chat(client, "Leaf blast", thread_id=thread)
    assert final["status"] == "answered"
    assert final["tools_called"][-1] == "ask_advisory_agent"
    assert set(final["findings"]) == {"knowledge", "weather", "farm_context"}
    assert "Should I spray?" in models["orchestrator"].received[0][0].text


def test_question_limit_and_topic_switch(client, vector_store):
    _, models = use_orchestrator(
        vector_store, extractor=script(turn("decision"), turn("reply"), turn("reply"),
                                       turn("field_state"), turn("knowledge")),
        orchestrator=[AIMessage(content="A new topic.")],
    )
    thread = chat(client, "Can I spray?")["thread_id"]
    assert chat(client, "Unsure", thread_id=thread)["status"] == "needs_clarification"
    end = chat(client, "Still unsure", thread_id=thread)
    assert end["status"] == "insufficient_information" and "?" not in end["answer"]
    assert not end["tools_called"]
    assert chat(client, "Is my field stressed?", thread_id=thread)["status"] == "needs_clarification"
    assert chat(client, "What is urea?", thread_id=thread)["status"] == "answered"
    assert models["orchestrator"].calls == 1


@pytest.mark.parametrize("extracted", ["Minneriya", "Minneriya paddy field", "my Minneriya paddy field"])
def test_minneriya_paddy_field_stress(client, vector_store, extracted):
    use_orchestrator(vector_store, extractor=script(turn("field_state", extracted)), **FIELD_STATE)
    reply = chat(client, "Is my Minneriya paddy field stressed?")
    assert reply["status"] == "answered"
    assert reply["requirements"]["field_id"] == MINNERIYA
    assert set(reply["findings"]) == {"farm_context", "weather"}


@pytest.mark.parametrize("description, expected", [
    ("Minneriya Paddy Fields", MINNERIYA),
    ("my Minneriya farm", MINNERIYA),
    ("my farm in Kala Wewa", "SL-PADDY-KALA-WEWA"),
    ("Kala Wewa paddy field", "SL-PADDY-KALA-WEWA"),
    (MINNERIYA, MINNERIYA),
    ("my paddy field", None),
    ("Unknown Valley field", None),
    ("verification field", None),  # Several catalogue entries share this description.
])
def test_registered_field_descriptions(description, expected):
    async def lookup():
        return await resolve_field(await load_fake_fieldsat(), description)

    field = asyncio.run(lookup())
    assert (field["id"] if field else None) == expected


def test_unknown_field_stops_before_specialists(client, vector_store):
    use_orchestrator(vector_store, extractor=script(turn("field_state", "Unknown Valley")))
    assert chat(client, "Is Unknown Valley healthy?")["status"] == "insufficient_information"


def test_golden_runner_replays_setup(vector_store):
    item, = load_items("clarify-return")
    agent, _ = use_orchestrator(vector_store, extractor=script(turn("field_update", "Minneriya"), turn("decision")))
    runner = Runner(ChatService(agent), None, None)
    output = asyncio.run(runner.answer(item, "test"))
    assert output["status"] == item.status and "problem" in output["answer"]
    assert output["tools"] == []


def test_intake_failure_stops_before_specialists(client, vector_store):
    _, models = use_orchestrator(vector_store, extractor=RunnableLambda(lambda messages: None))
    response = chat(client, "Should I spray?")
    assert response["status"] == "insufficient_information"
    assert all(model.calls == 0 for model in models.values())


def test_moderation_precedes_field_lookup(client, vector_store):
    async def flagged(text):
        return True

    store = InMemoryStore()
    use_orchestrator(vector_store, settings=Settings(_env_file=None), moderate=flagged,
                     store=store, extractor=script(turn("field_update", "Minneriya")))
    assert "input_flagged" in chat(client, "My field is Minneriya")["guardrails"]
    assert not asyncio.run(read_farm(store, "farmer-001"))


def test_changed_field_clears_stale_task_and_findings(client, vector_store):
    agent, _ = use_orchestrator(
        vector_store, extractor=script(turn("field_state", "Minneriya"), turn("field_update", "Kala Wewa")),
        **FIELD_STATE,
    )
    initial = chat(client, "Is my Minneriya field stressed?")
    assert initial["requirements"]["field_id"] == MINNERIYA
    changed = chat(client, "I moved to Kala Wewa.", thread_id=initial["thread_id"])
    assert changed["requirements"] is None and not changed["findings"]
    assert (asyncio.run(read_farm(agent.store, "farmer-001")))["field_id"] == "SL-PADDY-KALA-WEWA"
