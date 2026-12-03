"""The agent's tools: plain Python tools, plus Action Gateway tools when attached.

When agents.yaml attaches DigitalOcean's managed tool catalog (`- do.actions`
under tools), the platform puts the session's gateway endpoint in
HARNESS_MCP_URL_DO_ACTIONS. It is a plain MCP endpoint pinned to the session,
so no credential is needed. Outside Managed Agents (for example under
`langgraph dev` on your machine) the variable is unset and the agent runs with
LOCAL_TOOLS only.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

from langchain_core.tools import BaseTool, tool


@tool
def current_utc_time() -> str:
    """Return the current date and time in UTC, in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# Add your own @tool functions here.
LOCAL_TOOLS: list[BaseTool] = [current_utc_time]


async def action_gateway_tools() -> list[BaseTool]:
    url = os.environ.get("HARNESS_MCP_URL_DO_ACTIONS")
    if not url:
        return []

    from langchain_mcp_adapters.client import MultiServerMCPClient

    # Tools keep the names the gateway advertises (exa_web_search). Each tool
    # call opens its own MCP session, so there's no connection to keep open.
    client = MultiServerMCPClient(
        {"do_actions": {"url": url, "transport": "streamable_http"}}
    )
    return await client.get_tools()
