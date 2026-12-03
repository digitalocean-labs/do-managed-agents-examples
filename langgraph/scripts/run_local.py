"""Run one turn of the graph on your machine, without the Agent Server.

    python scripts/run_local.py "what time is it in UTC?"

Settings come from .env (copy .env.example). For the full Agent Server with
LangGraph Studio, the way Managed Agents serves the graph, run `langgraph dev`
instead (see the README).
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


async def run(text: str) -> None:
    from my_agent.agent import make_graph

    graph = await make_graph()
    async for update in graph.astream({"messages": [("user", text)]}, stream_mode="updates"):
        for node, delta in update.items():
            print(f"[{node}]", file=sys.stderr)
            for message in delta.get("messages", []):
                for call in getattr(message, "tool_calls", None) or []:
                    print(f"  tool call {call['name']}({call['args']})", file=sys.stderr)
                if node == "tools":
                    print(f"  -> {message.content}", file=sys.stderr)
    print(message.content)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("text", help="the turn's prompt text")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    sys.path.insert(0, str(ROOT))
    asyncio.run(run(args.text))


if __name__ == "__main__":
    main()
