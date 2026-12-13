"""Collect requirements once per turn, before the orchestrator can call a specialist."""

import json
import logging

from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain_core.messages import AIMessage
from langgraph.runtime import Runtime

from agrivibe.agents.orchestrator.memory import AgriVibeState, FarmerContext
from agrivibe.agents.orchestrator.prompts import INTAKE_PROMPT
from agrivibe.agents.orchestrator.schemas import Intake
from agrivibe.core.guardrails import redact_phones
from agrivibe.core.mcp import FieldSat
from agrivibe.service.fields import excerpt, namespace, read_farm, resolve_field

logger = logging.getLogger(__name__)


class AskFirst(AgentMiddleware[AgriVibeState, FarmerContext]):
    """The model identifies intent. This controller decides when to ask a follow-up."""

    def __init__(self, extractor, fieldsat: FieldSat):
        self.extractor = extractor
        self.fieldsat = fieldsat

    @hook_config(can_jump_to=["end"])
    async def abefore_agent(self, state: AgriVibeState, runtime: Runtime[FarmerContext]) -> dict:
        message = redact_phones(state["messages"][-1].text)
        pending = state.get("pending") or {}
        user_id = runtime.context.user_id
        update = {"pending": None, "request_context": {}, "farm": {}, "status": "answered"}

        def stop(answer: str, status: str = "insufficient_information") -> dict:
            return {**update, "messages": [AIMessage(content=answer)], "jump_to": "end", "status": status}

        try:
            intake: Intake = await self.extractor.ainvoke([
                ("system", INTAKE_PROMPT),
                ("human", json.dumps({"pending": pending, "latest": message})),
            ])
            if intake is None:
                raise ValueError("Missing intake")
        except Exception as error:  # noqa: BLE001 - extractor or schema failure, no specialist calls
            logger.warning("Intake unavailable: %s", type(error).__name__)
            return stop("I couldn't understand the request reliably. Please try again.")

        continuing = bool(pending) and intake.intent == "reply"
        previous = pending if continuing else {}
        intent = previous.get("intent", intake.intent)
        field_name = excerpt(intake.field, message)
        field = None
        if field_name:
            try:
                field = await resolve_field(self.fieldsat, field_name)
            except Exception as error:  # noqa: BLE001 - FieldSat may be unreachable
                logger.warning("Field lookup failed: %s", type(error).__name__)
                return stop("I couldn't check the field registry. Please try again later.")
            if not field:
                return stop("I couldn't match that field uniquely. Please provide a registered field name or ID.")

        old = await read_farm(runtime.store, user_id)
        farm = old
        if field and intake.own_field:
            farm = {"field_id": field["id"], "crop": field["crop"]}
            await runtime.store.aput(namespace(user_id), "farm", farm)
        update["farm"] = farm if not field or field["id"] == farm.get("field_id") else {}
        if farm != old:
            update["requirements"] = None
        if intent == "field_update":
            if field and intake.own_field:
                return stop(f"I'll use {field['name']} for your field.", "answered")
            return stop("I couldn't identify your field.")

        field_id = field["id"] if field else previous.get("field_id") or farm.get("field_id")
        problem = excerpt(intake.problem, message) or previous.get("problem")
        if problem and problem.lower().strip(" ?.") in {"spray", "spraying", "should i spray"}:
            problem = None
        request = {
            "intent": intent, "question": previous.get("question", message),
            "field_id": field_id, "problem": problem,
        }
        update["request_context"] = request
        if field_id != old.get("field_id") or intent in {"field_state", "decision"}:
            update["requirements"] = None

        missing = None
        if intent in {"decision", "field_state"} and not field_id:
            missing = "field"
        elif intent == "decision" and not problem:
            missing = "problem"
        if missing:
            count = previous.get("count", 0)
            if count >= 2:
                detail = "a registered field" if missing == "field" else "a specific crop problem"
                return stop(f"I still need {detail} to advise you. No recommendation was made.")
            update["pending"] = {**request, "missing": missing, "count": count + 1}
            question = "Which field is this about?" if missing == "field" else "What problem are you seeing in the crop?"
            return stop(question, "needs_clarification")
        return update
