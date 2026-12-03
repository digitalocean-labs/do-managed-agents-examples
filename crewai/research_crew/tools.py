"""Action Gateway tools, attached only when the session provides them.

When agents.yaml attaches DigitalOcean's managed tool catalog (`- do.actions`
under tools), the platform puts the session's gateway endpoint in
HARNESS_MCP_URL_DO_ACTIONS. It is a plain MCP endpoint pinned to the session,
so no credential is needed. Outside Managed Agents (for example when you run
the Crew locally) the variable is unset and the Crew runs without these tools.

To turn this on, uncomment the tools and permissions blocks in agents.yaml,
which select, preload and allow the tools named in ACTION_GATEWAY_TOOLS.
requirements.txt already installs crewai-tools[mcp].
"""

from __future__ import annotations

import os
from typing import Any

# Provider-qualified slugs: exa_web_search, not web_search. Every name here must
# also be listed under tools and preload_tools in agents.yaml, or the
# gateway won't advertise it by name.
ACTION_GATEWAY_TOOLS = ["exa_web_search"]

# Held at module scope so the MCP connection lives as long as the Crew does.
_adapter: Any = None


def action_gateway_tools() -> list[Any]:
    global _adapter

    url = os.environ.get("HARNESS_MCP_URL_DO_ACTIONS")
    if not url:
        return []

    try:
        from crewai_tools import MCPServerAdapter
    except ImportError as e:
        raise RuntimeError(
            "HARNESS_MCP_URL_DO_ACTIONS is set but crewai-tools[mcp] is not "
            "installed. Add it back to requirements.txt."
        ) from e

    # Use MCPServerAdapter rather than Agent(mcps=[MCPServerHTTP(...)]): the
    # latter prefixes tool names with the endpoint URL and truncates them, so
    # the model sees names ending in a hash.
    _adapter = MCPServerAdapter(
        {"url": url, "transport": "streamable-http"},
        *ACTION_GATEWAY_TOOLS,
    )
    return list(_adapter.tools)
