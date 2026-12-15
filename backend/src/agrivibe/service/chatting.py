import asyncio
from datetime import UTC, datetime
from uuid import uuid4

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, BaseMessage

from agrivibe.agents.orchestrator.memory import FarmerContext
from agrivibe.core.guardrails import start_recording
from agrivibe.core.tracing import Observability, run_config
from agrivibe.models.chat import ChatResponse, Thread, ThreadSummary
from agrivibe.service.answering import current_turn


def tools_called(messages: list[BaseMessage]) -> list[str]:
    """Lists the tools the orchestrator called, in order.

    Args:
        messages: The orchestrator's messages for one turn.

    Returns:
        The tool names. A specialist's own tool calls are not here: they stay inside
        the specialist's run.
    """
    return [call["name"] for message in messages if isinstance(message, AIMessage) for call in message.tool_calls]


class ChatService:
    """Runs the farmer's messages through the orchestrator."""

    def __init__(
        self,
        orchestrator,
        tracer: BaseCallbackHandler | None = None,
        observability: Observability | None = None,
        tags: list[str] | None = None,
    ):
        """Initializes the service.

        Args:
            orchestrator: The agent built by `build_orchestrator`.
            tracer: A callback handler to trace with, or None. Tests pass a recording one.
            observability: Langfuse, one trace per turn with a known id (Lesson 3). Takes precedence over `tracer`.
            tags: Tags for every trace, for example ["guardrails:on"].
        """
        self.orchestrator = orchestrator
        self.tracer = tracer
        self.observability = observability
        self.tags = tags or []
        self.owners: dict[str, str] = {}
        self.history: dict[str, Thread] = {}
        self.locks = [asyncio.Lock() for _ in range(64)]

    def _lock(self, user_id: str) -> asyncio.Lock:
        return self.locks[hash(user_id) % len(self.locks)]

    async def chat(self, message: str, user_id: str, thread_id: str | None = None) -> ChatResponse:
        """Sends one message to the orchestrator and returns its reply.

        Args:
            message: What the farmer wrote.
            user_id: Who wrote it. Keys the farmer's long-term memory.
            thread_id: The conversation to continue. A new one is started when empty.

        Returns:
            The reply, the tools the orchestrator called for it, and the saved requirements
            and findings.
        """
        async with self._lock(user_id):
            thread_id = thread_id or str(uuid4())
            if self.owners.setdefault(thread_id, user_id) != user_id:
                raise UnknownThread
            reply = await self._turn(message, user_id, thread_id)
            now = datetime.now(UTC)
            if thread_id not in self.history:
                self.history[thread_id] = Thread(
                    thread_id=thread_id, title=" ".join(message.split()), updated_at=now, turns=0, history=[]
                )
            thread = self.history[thread_id]
            thread.history.append(reply)
            thread.turns = len(thread.history)
            thread.updated_at = now
            return reply

    def list_threads(self, user_id: str) -> list[ThreadSummary]:
        """Return only the current farmer's completed conversations, most recent first."""
        threads = [
            ThreadSummary.model_validate(thread, from_attributes=True)
            for key, thread in self.history.items() if self.owners[key] == user_id
        ]
        return sorted(threads, key=lambda thread: thread.updated_at, reverse=True)

    def get_thread(self, thread_id: str, user_id: str) -> Thread:
        """Read the recorded replies without invoking the agent or changing its checkpoint."""
        if self.owners.get(thread_id) != user_id or thread_id not in self.history:
            raise UnknownThread
        return self.history[thread_id]

    async def _turn(self, message: str, user_id: str, thread_id: str) -> ChatResponse:
        trace_id, tracer = None, self.tracer
        if self.observability is not None:
            trace_id, tracer = self.observability.new_trace()
        events = start_recording()  # guardrails and tool errors append here during the run
        result = await self.orchestrator.ainvoke(
            # The empty findings clear the last question's evidence (see merge_findings).
            {"messages": [{"role": "user", "content": message}], "findings": {},
             "status": "answered", "request_context": {}},
            run_config("chat", thread_id, tracer, user_id, self.tags),
            context=FarmerContext(user_id=user_id),
        )
        if self.observability is not None and trace_id is not None:
            self.observability.record_events(trace_id, events)
            self.observability.record_intake(trace_id, result)
        return ChatResponse(
            message=message,
            user_id=user_id,
            thread_id=thread_id,
            answer=result["messages"][-1].text,
            status=result.get("status", "answered"),
            tools_called=tools_called(current_turn(result["messages"])),
            requirements=result.get("requirements"),
            findings=result.get("findings") or {},
            trace_id=trace_id,
            guardrails=sorted({name for name, _ in events}),
        )


class UnknownThread(Exception):
    """The supplied conversation is not available to this farmer."""
