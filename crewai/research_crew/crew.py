"""A two-agent research Crew, ready to run on DigitalOcean Managed Agents.

This is a standard CrewAI application with no platform-specific imports. The
platform clones this repository, installs requirements.txt, and imports the
`crew` variable below (named in crewai.json). Every turn becomes one
`crew.kickoff(inputs=...)`, and the {placeholders} in agent and task text are
filled from those inputs.

The kickoff inputs are declared in agents.yaml under crewai.inputs:

  topic            string   filled from the turn's prompt text (prompt_key)
  audience         string   who the summary is written for
  max_facts        integer  how many facts the researcher returns
  include_sources  boolean  whether the writer cites sources

Rename, add or remove placeholders freely, but keep agents.yaml in step: every
placeholder needs either a default there or a value in each turn.
"""

from __future__ import annotations

import os

from crewai import LLM, Agent, Crew, Process, Task

from research_crew.tools import action_gateway_tools


def _require(name: str) -> str:
    """Read a required setting, failing at import with a clear message."""
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(
            f"{name} is not set. On Managed Agents, declare it in agents.yaml "
            "(env or secrets); locally, copy .env.example to .env and fill it in."
        )
    return value


# Managed Agents injects env and secrets from agents.yaml as ordinary process
# environment variables. provider="openai" keeps every model name on the
# OpenAI-compatible wire format, whatever the model is called.
llm = LLM(
    model=_require("HARNESS_INFERENCE_MODEL"),
    base_url=_require("HARNESS_INFERENCE_BASE_URL"),
    api_key=_require("HARNESS_INFERENCE_API_KEY"),
    provider="openai",
    temperature=0.2,
)

# Empty unless agents.yaml attaches Action Gateway tools (see research_crew/tools.py).
tools = action_gateway_tools()

researcher = Agent(
    role="Researcher",
    goal="Find accurate, current information about {topic} for {audience}",
    backstory=(
        "You are a meticulous researcher. You prefer short, verifiable facts "
        "over speculation, and you say so when you are unsure."
    ),
    llm=llm,
    tools=tools,
    allow_delegation=False,
)

writer = Agent(
    role="Writer",
    goal="Explain {topic} clearly to {audience}",
    backstory="You turn research notes into short, plain-language summaries.",
    llm=llm,
    allow_delegation=False,
)

research_task = Task(
    description=(
        "Research {topic} and list the {max_facts} most important facts that "
        "{audience} should know. Cite sources: {include_sources}. When that "
        "is True, give a source for each fact."
    ),
    expected_output="A numbered list of {max_facts} short facts.",
    agent=researcher,
)

write_task = Task(
    description=(
        "Using the research, write a summary of {topic} for {audience}: one "
        "short paragraph, then the facts as bullets. Cite sources: "
        "{include_sources}. When that is True keep the research's citations, "
        "and otherwise leave them out."
    ),
    expected_output="One paragraph followed by a bulleted list of facts.",
    agent=writer,
    context=[research_task],
)

# This is the variable crewai.json points to: "crew": "research_crew.crew:crew".
# It must be a constructed Crew, not a factory. Don't set human_input=True on
# any Task: it blocks on console input, so the platform rejects it at boot.
crew = Crew(
    agents=[researcher, writer],
    tasks=[research_task, write_task],
    process=Process.sequential,
)
