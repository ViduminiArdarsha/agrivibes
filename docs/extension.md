# Market Agent and Ask First

A farmer can look up a price directly or combine market and weather evidence for a selling decision.

```mermaid
flowchart TD
  Chat[POST /chat] --> Guards[Input guardrails]
  Guards --> Intake[Ask First]
  Intake -->|Resolve a named field| MCP[FieldSat MCP]
  Intake -->|Missing detail| Question[One question on this thread]
  Intake -->|Complete request| Router[Orchestrator]
  Router --> Market[Market Agent]
  Market --> Prices[Market MCP · 8002]
  Prices --> Data[market_prices.json]
  Market --> Results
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

## Case 1 · The Fifth Specialist

The [market service](../market-mcp/README.md) reads 12 fictional observations and two guarantees.
JSON keeps numeric amounts, week labels, source and simulated status together. Validation runs at startup.
The backend discovers the tools over HTTP. Only the Market specialist gets access to them.

The LLM classifies the request once during intake. A fixed route then dispatches real LangChain tools.
The Market Agent is a stateless LangChain runnable. It chooses the price and guarantee calls from that
structured request, validates the returned evidence and computes changes in Python. A price-only answer
uses the specialist summary directly. This avoids a second model call to rewrite a number.

For a sale, save the field requirements and ask Market and Weather in parallel. Advisory receives the
shared findings after both finish. With no variety specified, show both separately. Historical comparisons
cannot predict the next two weeks. When price evidence is missing, return the unavailable message without a price.
Gradio displays the summary and simulated status under Market agent. The API keeps the existing chat shape,
adding `ask_market_agent` to tool history and `market` to findings with quotes grouped by variety.

See the [runbook](market.md) for both MCP servers, offline recovery and manual checks.

## Case 5 · Ask First

The intake model classifies the message and extracts field and problem excerpts. Python checks them against the message, resolves registered fields, and decides whether to pause. A prompt alone cannot enforce the question limit or prevent early specialist calls.

| Intent | Required details | Specialist routing |
| --- | --- | --- |
| Knowledge | None | FieldOracle |
| Price | Variety for a specific quote | Market only |
| Sell or wait | Field | Market and Weather, then Advisory |
| Field state | Field | Relevant field and weather specialists |
| Decision | Field and specific problem or task | Gather evidence in parallel, then advisory |

The existing in-memory store remembers the farmer's field and crop. A thread checkpoint holds the original question, collected details and question count. A reply continues that request. A new topic clears the pending question. An unrelated farmer cannot resume the thread. Browser-local identity is suitable for the demo and offers no login or account recovery.

`POST /chat` accepts the existing message, user ID and optional thread ID. Return the same thread ID on follow-ups. The response status is `needs_clarification` while waiting, `insufficient_information` after two unsuccessful questions or an unresolved request, and `answered` on completion. The registry may be consulted to identify a place during clarification. No specialist is invoked on that turn.

Langfuse records clarification counts, intent, status and the detail requested from the farmer.
