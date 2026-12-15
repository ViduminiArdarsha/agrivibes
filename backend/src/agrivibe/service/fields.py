"""Resolve fields and read the current farmer's in-memory field."""

import re

from langgraph.store.base import BaseStore

from agrivibe.core.mcp import FieldSat, pick_tools


def namespace(user_id: str) -> tuple[str, str]:
    """Escape dots, which are reserved in LangGraph namespace labels."""
    return ("farmers", user_id.replace("%", "%25").replace(".", "%2E").replace("\0", "%00"))


async def read_farm(store: BaseStore, user_id: str) -> dict[str, str]:
    item = await store.aget(namespace(user_id), "farm")
    return dict(item.value) if item else {}


def excerpt(value: str | None, message: str) -> str | None:
    """Do not accept inferred values or snippets copied from earlier turns."""
    if value and 0 < len(value.strip()) <= 100 and "[REDACTED" not in value:
        match = re.search(r"(?<!\w)" + re.escape(value.strip()) + r"(?!\w)", message, re.IGNORECASE)
        if match:
            return match.group()
    return None


def normalise(name: str) -> str:
    return " ".join(re.findall(r"\w+", name.casefold()))


def location_query(name: str) -> str:
    """Remove surrounding field descriptions while keeping multi-word locations intact."""
    query = normalise(name).removeprefix("my ")
    description = r"(?:paddy )?(?:fields?|farms?)"
    query = re.sub(rf"^{description} (?:in|at) ", "", query)
    query = re.sub(rf"(?:^| ){description}$", "", query)
    return "" if query in {"my", "paddy", "sl"} else query


async def resolve_field(fieldsat: FieldSat, name: str) -> dict | None:
    """Accept a registered ID, name or unambiguous location in the FieldSat catalogue."""
    tool, = pick_tools(fieldsat.tools, "list_fields")
    result = await tool.ainvoke({"type": "tool_call", "name": "list_fields", "id": "registry", "args": {}})
    fields = result.artifact["structured_content"]["fields"]
    original = normalise(name)
    ids = [field for field in fields if original == normalise(field["id"])]
    if ids:
        return ids[0] if len(ids) == 1 else None
    query = location_query(name)
    if not query:
        return None
    matches = [
        field for field in fields
        if query in {normalise(field["id"]), normalise(field["id"].removeprefix("SL-PADDY-"))}
        or f" {query} " in f" {normalise(field['name'])} "
    ]
    return matches[0] if len(matches) == 1 else None
