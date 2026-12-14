# Case 5 · Evaluation report

## Local results

The offline suites use scripted model responses, an in-process MCP server and fake retrieval. They verify control flow and data handling. Live model quality, deployment latency and Langfuse delivery require a separate run.

| Suite | Passed | Main checks |
| --- | ---: | --- |
| Backend | 60 | Guardrails, routing and clarification |
| Frontend | 46 | API parsing, browser isolation and clarification |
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

The dataset contains seven original scenarios and eight Ask First scenarios. The original gate thresholds and baseline are unchanged. From the backend directory, with the model credentials configured, run the following commands.

```bash
uv run python -m evals.run_evals --set full --runs 1 --no-langfuse
uv run python -m evals.gate
```

The runner replays setup turns and checks status, call order and forbidden calls before judging the answer. The results file is `backend/evals/results/latest.json`.

**Pending verification** includes live-model scoring and the deployed frontend. Run the Ask First acceptance examples, at least four variations, baseline knowledge, field-state and decision questions, and two failure scenarios. Record at least 12 scenarios with the exact input, expected tools and behavior, actual result, pass or fail, and Langfuse trace URL.
