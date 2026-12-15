from api.models import Finding, Turn
from contracts.messages import turn_messages


def test_market_evidence():
    summary = "Nadu guaranteed price LKR 110/kg, Week 6 LKR 125/kg."
    turn = Turn(
        message="Compare Nadu",
        answer=summary,
        tools_called=["ask_market_agent"],
        findings={"market": Finding(summary=summary, data={"simulated": True})},
    )
    messages = turn_messages(turn, 0)
    assert messages[-1]["content"] == summary
    step = messages[2]
    assert "Simulated **Yes**" in step["content"]
    assert step["metadata"]["title"] == "Market agent"
    assert summary in step["content"]
    turn.findings["market"] = Finding(summary="Market prices unavailable", data={})
    step = turn_messages(turn, 0)[2]
    assert step["metadata"]["log"] == "No data"
    assert "unavailable" in step["content"]
