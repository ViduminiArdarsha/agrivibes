"""Load and switch chats without replaying turns."""

import re
from hashlib import sha256

import gradio as gr

import settings
from api import client
from api.client import BackendUnavailable, ConversationNotFound
from contracts import messages, page


def browser_user(token: str) -> str:
    """Never pass a browser-supplied string through as a farmer ID or URL path."""
    if not re.fullmatch("[a-f0-9]{32}", token or ""):
        raise gr.Error("Browser storage is unavailable. Reload the page to start a farmer session.")
    return "browser-" + sha256(token.encode()).hexdigest()


def identity(token: str | None) -> dict[str, str]:
    if settings.BACKEND_MODE == "lesson2":
        return {"user_id": browser_user(token or "")}
    return {}


def thread_list(selected: str | None, token: str | None = None):
    try:
        choices = page.thread_choices(client.agrivibe.list_threads(**identity(token)))
        return gr.Radio(choices=choices, value=selected, visible=bool(choices))
    except BackendUnavailable:
        return gr.skip()


def opened(thread_id: str, token: str | None):
    thread = client.agrivibe.get_thread(thread_id, **identity(token))
    return messages.chat_messages(thread.history), thread_id, thread.history, thread_list(thread_id, token)


def fresh(token: str | None = None):
    return [], None, [], thread_list(None, token)


def on_load(request: gr.Request, token: str | None = None):
    """Restore the URL only after the browser has supplied its identity."""
    thread_id = request.query_params.get("thread") or None
    if not client.agrivibe.is_up():
        offline = gr.Markdown(page.offline_alert(settings.API), visible=True)
        return offline, [], thread_id, [], gr.skip()
    if thread_id:
        try:
            return gr.Markdown(visible=False), *opened(thread_id, token)
        except ConversationNotFound:
            pass
        except BackendUnavailable as error:
            return gr.Markdown(str(error), visible=True), [], thread_id, [], gr.skip()
    return gr.Markdown(visible=False), *fresh(token)


def open_thread(thread_id: str | None, token: str | None = None):
    if not thread_id:
        return (gr.skip(),) * 4
    try:
        return opened(thread_id, token)
    except BackendUnavailable as error:
        gr.Warning(str(error))
        return fresh(token)


def delete_thread(thread_id: str | None):
    """Deletes the open conversation, after the browser asked the farmer to confirm."""
    if not thread_id:
        return (gr.skip(),) * 4
    try:
        client.agrivibe.delete_thread(thread_id)
    except ConversationNotFound:
        pass  # already gone
    except BackendUnavailable as error:
        gr.Warning(str(error))
        return (gr.skip(),) * 4
    gr.Info("Conversation deleted.")
    return fresh()
