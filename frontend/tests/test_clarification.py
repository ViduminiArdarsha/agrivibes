import json

import gradio as gr
import httpx
import pytest

from api.client import AgriVibeClient
from contracts.messages import chat_messages
from handlers.chat import browser_user


def test_browser_isolation_and_clarification():
    user = browser_user("a" * 32)
    assert user != browser_user("b" * 32)
    with pytest.raises(gr.Error):
        browser_user("../alice")

    def handler(request):
        body = json.loads(request.content)
        assert body["user_id"] == user
        return httpx.Response(200, json={**body, "thread_id": "t", "status": "needs_clarification",
                                         "answer": "Which field?", "tools_called": []})

    client = AgriVibeClient("http://test", transport=httpx.MockTransport(handler), lesson2_user_id="demo")
    reply = client.chat("Should I spray?", user_id=user)
    assert "One more detail" in chat_messages([reply])[-1]["content"]
