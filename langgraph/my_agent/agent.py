"""A tool-calling LangGraph agent, ready to run on DigitalOcean Managed Agents.

This is a standard LangGraph application with no platform-specific imports.
The platform clones this repository, installs requirements.txt, and serves the
graph named in langgraph.json with the official LangGraph Agent Server
(`langgraph dev`), the same server you run locally.

The graph is the classic ReAct loop:

    START -> agent -> (tool calls?) -> tools -> agent -> ... -> END

`agent` asks the model for the next step; `tools` runs whatever tools it
called. Each node shows up in the session's event stream as
`run.log: langgraph.update:<node>`, and the last AI message is streamed back
as the reply.
"""

# No `from __future__ import annotations` here: LangGraph reads the state
# TypedDict's annotations at runtime, and string annotations can fail to resolve
# when the Agent Server loads this file by path.
import os
from typing import Annotated, TypedDict

from langchain_core.messages import SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from my_agent.tools import LOCAL_TOOLS, action_gateway_tools

SYSTEM_PROMPT = (
    "You are a helpful assistant. Use your tools when they help you answer "
    "accurately, and say so when you are unsure."
)


class AgentState(TypedDict):
    # The platform streams the content of the last AI message in `messages`
    # as the reply text.
    messages: Annotated[list, add_messages]


def _require(name: str) -> str:
    """Read a required setting, failing at load with a clear message."""
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(
            f"{name} is not set. On Managed Agents, declare it in agents.yaml "
            "(env or secrets); locally, copy .env.example to .env and fill it in."
        )
    return value


# Managed Agents injects env and secrets from agents.yaml as ordinary process
# environment variables. Built once at module scope so every turn reuses it.
#
# streaming=True matters beyond latency: it makes langchain-openai emit
# per-token events, which is what the platform keys the streamed reply off.
llm = ChatOpenAI(
    model=_require("HARNESS_INFERENCE_MODEL"),
    base_url=_require("HARNESS_INFERENCE_BASE_URL"),
    api_key=_require("HARNESS_INFERENCE_API_KEY"),
    temperature=0,
    streaming=True,
)


def build_graph(tools: list):
    model = llm.bind_tools(tools) if tools else llm

    def agent(state: AgentState) -> dict:
        messages = [SystemMessage(SYSTEM_PROMPT), *state["messages"]]
        return {"messages": [model.invoke(messages)]}

    workflow = StateGraph(AgentState)
    workflow.add_node("agent", agent)
    workflow.add_edge(START, "agent")
    if tools:
        workflow.add_node("tools", ToolNode(tools))
        # Routes to "tools" when the model called one, otherwise to END.
        workflow.add_conditional_edges("agent", tools_condition)
        workflow.add_edge("tools", "agent")
    else:
        workflow.add_edge("agent", END)
    return workflow.compile()


_graph = None


async def make_graph():
    """The factory langgraph.json points at: "./my_agent/agent.py:make_graph".

    A factory rather than a compiled graph, so the Action Gateway's tool list
    can be fetched asynchronously. The Agent Server calls it on every run, so
    the graph is built once and reused: a session's tool selection doesn't
    change while it runs. With no gateway attached (or when you run locally)
    the agent gets only LOCAL_TOOLS.
    """
    global _graph
    if _graph is None:
        _graph = build_graph([*LOCAL_TOOLS, *await action_gateway_tools()])
    return _graph
