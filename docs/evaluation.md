# Cases 1 and 5 · Evaluation report

## Local results

The offline suites use scripted model responses, an in-process MCP server and fake retrieval. They verify control flow and data handling. Live model quality, deployment latency and Langfuse delivery require a separate run.

| Suite | Passed | Main checks |
| --- | ---: | --- |
| Backend | 83 | Guardrails, routing, clarification and eight scripted market replays |
| Market MCP | 20 | JSON coverage, validation, discovery and price tool contracts |
| Frontend | 47 | API parsing, browser isolation and clarification |
| FieldSat | 55 | Provider behavior, fixtures and MCP contracts |

### Observations

| Scenario | Expected behavior | Observed |
| --- | --- | --- |
| “Should I spray?” → “Minneriya” → “Leaf blast” | Ask for field, then problem, then advise | Two clarification turns without specialists, followed by the decision workflow |
| New chat for a farmer with a field | Skip the field question | Asked only for the problem |
| Two inconclusive replies | Stop prompting | Returned `insufficient_information` |
| Different user on an existing thread | Reject access | HTTP 404 |

On Windows, FieldSat originally failed test collection because the Asia/Colombo time zone was unavailable. Adding the Windows-only `tzdata` dependency resolved it.

## Model evaluation

The dataset contains seven original scenarios, eight Ask First scenarios and eight Market scenarios. The original gate thresholds and baseline are unchanged. From the backend directory, with the model credentials configured, run the following commands.

```bash
uv run python -m evals.run_evals --set full --runs 1 --no-langfuse
uv run python -m evals.gate
```

The runner replays setup turns and checks status, call order and forbidden calls before judging the answer. The results file is `backend/evals/results/latest.json`.

### Case 1 results

The four suites passed 205 tests in total. FieldSat in demo mode and the Market server also ran together over local HTTP.
The MCP smoke test verified the two tool names, Nadu Week 5 at 123 and the Samba guarantee at 120.
The backend adapter calculated the Nadu difference of 15 LKR/kg and returned no price data when Market stopped.

The initial sandboxed model run could not reach OpenAI. The connected run used the configured model and judge,
fixed MCP data, empty guide retrieval and no Langfuse upload. Seven of eight market items passed in one run.
The top-dressing answer used Knowledge but also listed fields and saved requirements. The original checks caught
both extra calls. Knowledge requests now expose only the Knowledge tool. All eight scripted replays passed after
the fix, including a check on the tools visible to the model. A live rescore of the fix and the full 23-item run
are outstanding. No baseline or gate threshold was changed.

| Input or case | First connected run | Offline routing after fix |
| --- | --- | --- |
| Nadu last week | Pass, Week 5 at 123 LKR/kg | Pass |
| Sell or wait in Minneriya | Pass, both varieties and weather before Advisory | Pass |
| First top dressing in Minneriya | Fail, extra field calls | Pass |
| Market unavailable | Pass, no invented price | Pass |
| Samba guarantee | Pass, 120 LKR/kg | Pass |
| Nadu comparison | Pass, 15 LKR/kg higher | Pass |
| Keeri Samba | Pass, no substitute quote | Pass |
| Missing variety then Samba | Pass, Week 5 at 140 LKR/kg | Pass |

To reproduce only the eight connected market items from the backend directory, run
`uv run python -m evals.run_evals --set market --runs 1 --no-langfuse --no-pinecone --out market.json`.
The outage item has its own service with price discovery disabled. Other items keep their simulated server.
The Compose YAML and published ports were checked locally. Container startup still needs Docker.

**Pending verification** includes the deployed frontend. Run the Ask First acceptance examples, at least four variations, baseline knowledge, field-state and decision questions, and two failure scenarios. Record at least 12 scenarios with the exact input, expected tools and behavior, actual result, pass or fail, and Langfuse trace URL.
