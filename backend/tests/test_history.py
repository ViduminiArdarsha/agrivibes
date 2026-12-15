"""History reads must preserve evidence, identity and the live Ask First checkpoint."""

from tests.test_chat import FIELD_STATE, chat, use_orchestrator
from tests.test_clarification import script, turn

OWNER = {"X-Farmer-ID": "alice"}


def test_history_isolation_and_resume(client, vector_store):
    use_orchestrator(vector_store, extractor=script(
        turn("field_state"), turn("decision"), turn("decision"), turn("reply", "Minneriya")
    ), **FIELD_STATE)
    first = chat(client, "Is my field stressed?", "alice")
    second = chat(client, "Should I spray?", "alice")
    third = chat(client, "Should I fertilise?", "alice")
    path = "/threads/" + first["thread_id"]
    assert client.get("/threads").status_code == 422
    assert client.get("/threads", headers={"X-Farmer-ID": "bob"}).json() == []
    assert client.get(path, headers={"X-Farmer-ID": "bob"}).status_code == 404
    assert client.get(path, headers=OWNER).json()["history"] == [first]
    reply = chat(client, "Minneriya", "alice", first["thread_id"])
    assert set(reply["findings"]) == {"weather", "farm_context"}
    listing = client.get("/threads", headers=OWNER).json()
    assert [row["thread_id"] for row in listing] == [r["thread_id"] for r in (first, third, second)]
    assert listing[0]["turns"] == 2
    assert listing[0]["title"] == first["message"]
    assert client.get(path, headers=OWNER).json()["history"] == [first, reply]
    use_orchestrator(vector_store)
    assert client.get("/threads", headers=OWNER).json() == []
    assert client.get(path, headers=OWNER).status_code == 404
