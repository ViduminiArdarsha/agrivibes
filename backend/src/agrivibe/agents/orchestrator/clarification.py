"""Collect requirements once per turn, before the orchestrator can call a specialist."""

import json
import logging
import re

from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain_core.messages import AIMessage
from langgraph.runtime import Runtime

from agrivibe.agents.market.prompts import MARKET_PROMPT
from agrivibe.agents.orchestrator.memory import AgriVibeState, FarmerContext
from agrivibe.agents.orchestrator.prompts import INTAKE_PROMPT
from agrivibe.agents.orchestrator.schemas import Intake
from agrivibe.core.guardrails import redact_phones
from agrivibe.core.mcp import FieldSat
from agrivibe.service.fields import excerpt, namespace, read_farm, resolve_field

logger = logging.getLogger(__name__)


class AskFirst(AgentMiddleware[AgriVibeState, FarmerContext]):
    """The model identifies intent. This controller decides when to ask a follow-up."""

    def __init__(self, extractor, fieldsat: FieldSat, market_instructions: str = ""):
        self.extractor = extractor
        self.fieldsat = fieldsat
        self.prompt = INTAKE_PROMPT + MARKET_PROMPT + market_instructions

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
                ("system", self.prompt),
                ("human", json.dumps({"pending": pending, "latest": message})),
            ])
            if intake is None:
                raise ValueError("Missing intake")
        except Exception as error:  # noqa: BLE001 - extractor or schema failure, no specialist calls
            logger.warning("Intake unavailable: %s", type(error).__name__)
            return stop("I couldn't understand the request reliably. Please try again.")

        # A bare spray question proposes an action but supplies neither a
        # field nor a crop problem. Keep the clarification count on repeats.
        if re.fullmatch(r"\s*(?:should|can)\s+(?:i|we)\s+spray\s*[?.!]*\s*", message, re.IGNORECASE):
            intake = Intake(
                intent="reply" if pending.get("intent") == "decision" else "decision",
                field=None, own_field=False, problem=None,
            )

        continuing = bool(pending) and intake.intent == "reply"
        previous = pending if continuing else {}
        intent = previous.get("intent", intake.intent)
        # A direct action question is a decision even when it mentions timing.
        task = re.search(r"(?:^|[.?!])\s*should\s+(?:i|we)\s+(fertili[sz]e)\b", message, re.IGNORECASE)
        if task and intent in {"knowledge", "decision", "other", "field_state"}:
            intent = "decision"
        field_name = None if intent == "market_price" else excerpt(intake.field, message)
        # Recover a literal FieldSat ID when the extractor omits it. Keep the
        # registry lookup below authoritative, even if a saved field exists.
        if not field_name and intent in {"decision", "field_state", "sell_decision", "field_update"}:
            ids = set(re.findall(r"(?<![\w-])sl-paddy-[a-z0-9]+(?:-[a-z0-9]+)*(?![\w-])", message.lower()))
            if len(ids) > 1:
                return stop("Please specify one registered field name or ID.")
            if ids:
                field_name = ids.pop()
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
        if task and intent == "decision" and not problem:
            problem = task.group(1)
        if problem and problem.lower().strip(" ?.") in {"spray", "spraying", "should i spray"}:
            problem = None
        request = {
            "intent": intent, "question": previous.get("question", message),
            "field_id": field_id, "problem": problem,
        }
        if intent in {"market_price", "sell_decision"}:
            variety = excerpt(intake.variety, message) or previous.get("variety")
            # A supported name inside a longer variety must not silently become a quote.
            if re.search(r"\bkeeri[ -]+samba\b", message, re.IGNORECASE):
                variety = "Keeri Samba"
            explicit = re.search(r"\b(?:week\s+\d+|(?:this|current|last|next) week)\b", message, re.IGNORECASE)
            request.update(
                variety=variety,
                week=(explicit.group() if explicit else excerpt(intake.week, message)) or previous.get("week"),
                market_kind=previous.get("market_kind", intake.market_kind),
                both_varieties=intake.both_varieties or previous.get("both_varieties", False),
            )
        update["request_context"] = request
        if field_id != old.get("field_id") or intent in {"field_state", "decision", "market_price", "sell_decision"}:
            update["requirements"] = None

        missing = None
        if intent in {"decision", "field_state", "sell_decision"} and not field_id:
            missing = "field"
        elif intent == "decision" and not problem:
            missing = "problem"
        elif intent == "market_price" and not request["variety"] and not request["both_varieties"]:
            missing = "variety"
        if missing:
            count = previous.get("count", 0)
            if count >= 2:
                detail = {
                    "field": "a registered field",
                    "problem": "a specific crop problem",
                    "variety": "a rice variety",
                }[missing]
                return stop(f"I still need {detail} to advise you. No recommendation was made.")
            update["pending"] = {**request, "missing": missing, "count": count + 1}
            question = {
                "field": "Which field is this about?",
                "problem": "What problem are you seeing in the crop?",
                "variety": "Which rice variety are you asking about, Nadu or Samba?",
            }[missing]
            return stop(question, "needs_clarification")
        return update
