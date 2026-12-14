# Ask First

A farmer asking “Should I spray?” needs a useful follow-up.

```mermaid
flowchart TD
  Chat[POST /chat] --> Guards[Input guardrails]
  Guards --> Intake[Ask First]
  Intake -->|Resolve a named field| MCP[FieldSat MCP]
  Intake -->|Missing detail| Question[One question on this thread]
  Intake -->|Complete request| Router[Orchestrator]
  Router --> Weather[Weather]
  Router --> Farm[Farm context]
  Router --> Knowledge[FieldOracle]
  Weather --> MCP
  Farm --> MCP
  Knowledge --> Index[Pinecone]
  Weather --> Results[Findings and failures]
  Farm --> Results
  Knowledge --> Results
  Results -->|Decision| Advice[Advisory]
  Results -->|Other questions| Answer[Response with status]
  Advice --> Answer
```

## Case 5 · Ask First

The intake model classifies the message and extracts field and problem excerpts. Python checks them against the message, resolves registered fields, and decides whether to pause. A prompt alone cannot enforce the question limit or prevent early specialist calls.

| Intent | Required details | Specialist routing |
| --- | --- | --- |
| Knowledge | None | FieldOracle |
| Field state | Field | Relevant field and weather specialists |
| Decision | Field and specific problem or task | Gather evidence in parallel, then advisory |

The existing in-memory store remembers the farmer's field and crop. A thread checkpoint holds the original question, collected details and question count. A reply continues that request. A new topic clears the pending question. An unrelated farmer cannot resume the thread. Browser-local identity is suitable for the demo and offers no login or account recovery.

`POST /chat` accepts the existing message, user ID and optional thread ID. Return the same thread ID on follow-ups. The response status is `needs_clarification` while waiting, `insufficient_information` after two unsuccessful questions or an unresolved request, and `answered` on completion. The registry may be consulted to identify a place during clarification. No specialist is invoked on that turn.

Langfuse records clarification counts, intent, status and the detail requested from the farmer.
