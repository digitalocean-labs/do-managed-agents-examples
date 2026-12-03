# LangGraph example for DigitalOcean Managed Agents

A ready-to-deploy [LangGraph](https://docs.langchain.com/oss/python/langgraph) agent for DigitalOcean Managed Agents. Copy this repository, point `agents.yaml` at your copy, and you have a tool-calling agent running in its own sandbox, with optional Action Gateway tools.

The graph is a standard LangGraph application with **no platform-specific imports**. At session start the platform clones this repository at a pinned commit, installs `langgraph/requirements.txt`, and serves the graph named in `langgraph/langgraph.json` with the official LangGraph Agent Server (`langgraph dev`). Each turn runs the graph, and the reply streams back to `doctl` and the Console.

```
.
├── agents.yaml            # the agent spec you deploy (framework, model, tools)
├── langgraph.json         # tells the Agent Server where the graph lives
├── requirements.txt       # installed at session boot
├── my_agent/
│   ├── agent.py           # the graph: a ReAct loop (agent <-> tools)
│   └── tools.py           # your tools, plus Action Gateway tools when attached
├── scripts/
│   ├── run_local.py       # run one turn locally, without the Agent Server
│   └── pin_commit.py      # point agents.yaml at the commit you pushed
├── tests/test_graph.py    # offline checks for what fails a session at boot
└── .env.example           # local settings (copy to .env)
```

## Prerequisites

- A DigitalOcean account with Managed Agents access, and `doctl` with the `harness-runtime` commands.
- An OpenAI-compatible inference endpoint and API key, such as DigitalOcean Inference or OpenAI.
- Python 3.12 for local runs (the version in the `langgraph` image).

## Quickstart

**1. Copy this repository.** Fork it or use it as a template, clone your copy, and work from this folder:

```sh
cd langgraph
```

**2. Pin your commit.** The platform clones an exact commit, never a branch, so every session boots identical code. Push, then let the helper write your repository URL and `HEAD` SHA into `agents.yaml`:

```sh
git push
python scripts/pin_commit.py
```

The platform reads only your code from GitHub. `agents.yaml` is read by `doctl` on your machine, so you don't need to commit the pinned values.

**3. Choose a model.** Edit `env` in `agents.yaml`:

```yaml
env:
  HARNESS_INFERENCE_BASE_URL: https://inference.do-ai.run/v1   # include /v1
  HARNESS_INFERENCE_MODEL: anthropic-claude-4.5-sonnet
```

**4. Validate and create a session.** The API key is read from a file, so it never lands in the spec or your shell history:

```sh
doctl harness-runtime validate agents.yaml
doctl harness-runtime create agents.yaml --secret HARNESS_INFERENCE_API_KEY=@$HOME/.inference_key
```

Cold start takes around 20 seconds while the sandbox clones the repository, installs the dependencies, and starts the Agent Server.

**5. Talk to your agent.**

```sh
doctl harness-runtime launch <session>                            # interactive
doctl harness-runtime prompt <session> "what time is it in UTC?"  # one headless turn
doctl harness-runtime logs <session>                              # replay the event stream
doctl harness-runtime remove <session>                            # clean up
```

## Reading a run

| Event | Meaning |
|---|---|
| `run.started` | Your input started a run. |
| `run.log: langgraph.update:<node>` | A node ran. Here that's `agent` or `tools`, so the sequence shows each tool round trip. |
| `run.token_delta` | Reply text: the content of the last AI message in `messages`. |
| `run.completed` / `run.failed` | The run finished, or failed with the reason. |

## Run it locally

```sh
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest
cp .env.example .env        # fill in HARNESS_INFERENCE_API_KEY

pytest                                           # offline: no model calls
python scripts/run_local.py "what time is it in UTC?"
```

`pytest` and `run_local.py` need only `requirements.txt`. To also run the Agent Server and LangGraph Studio, install the LangGraph CLI yourself. It is optional and is not part of this repository:

```sh
pip install "langgraph-cli[inmem]"
set -a; source .env; set +a; langgraph dev
```

`langgraph dev` is the same server the platform runs, so a graph that loads there loads on the platform too. `langgraph.json` deliberately has no `env` key: on Managed Agents, settings come from `agents.yaml`, and a `.env` with real secrets must never be committed.

## Action Gateway tools

DigitalOcean's Action Gateway gives your agent governed access to hosted tools such as web search, web fetch and code execution. Credentials are brokered server-side and never reach your code or model. To give the agent web search, uncomment the `tools` and `permissions` blocks in `agents.yaml` and create a new session:

```yaml
tools:
  - do.actions: [exa_web_search]
permissions:
  default: deny
  rules:
    - tool: do.actions/exa_web_search
      action: allow
```

No code change is needed. The platform puts the session's gateway endpoint in `HARNESS_MCP_URL_DO_ACTIONS`, and `my_agent/tools.py` attaches it with `langchain-mcp-adapters` when the Agent Server loads the graph. No DigitalOcean library, token or egress entry is involved. Locally the variable is unset, so the agent gets only its own tools.

- **Preloading.** With 10 or fewer individual tools selected, they are preloaded for you, so the graph sees them by name. With more than 10, only toolbelts, or a bare `- do.actions`, the graph sees only the gateway's meta-tools (`action_search`, `action_invoke`, `action_code`). To choose explicitly, use `- do.actions: {tools: [...], preload_tools: [...]}`.
- **Slugs.** Tool names are provider-qualified: `exa_web_search`, not `web_search`.
- **Rules.** Set a `default` and use `allow` or `deny`. A graph has no approval prompt for gateway calls, so `ask` (and a missing default, which means `ask`) lets the call through without asking.

## Human-in-the-loop

Approval steps come from your graph, not from the agent spec. When a node calls LangGraph's `interrupt()`, the run pauses and an approval request appears in `doctl harness-runtime launch` and the Console. The answer resumes the graph: **approve** resumes with `True`, **reject** with `False`, and a typed note with that text.

```python
from langgraph.types import interrupt

def send_reply(state):
    approved = interrupt({"question": "Send this reply?", "draft": state["draft"]})
    if not approved:
        return {"messages": [("ai", "Okay, not sending it.")]}
    ...
```

`permissions` rules never pause a LangGraph run; only `interrupt()` does.

## Private repositories

If your copy is private, the clone needs a GitHub credential. Add it under `secrets` in `agents.yaml`:

```yaml
secrets:
  GITHUB_TOKEN: oauth/github     # after `doctl harness-runtime auth github`
```

Or use a personal access token: declare `GITHUB_TOKEN: {source: tenantSecret}` and pass `--secret GITHUB_TOKEN=@path` at create. A fine-grained token with **Contents: Read** on the repository is enough. The token is sent as a header on the fetch only, and is never written into the repository URL or a git remote.

## Making it your own

- **Add tools.** Write `@tool` functions in `my_agent/tools.py` and add them to `LOCAL_TOOLS`.
- **Change the graph.** Edit `build_graph` in `my_agent/agent.py`. Keep a `messages` key in the state if you want chat-style replies. Graphs without one still run, but you get node events rather than a transcript.
- **Rename the package.** Update the path in the `graphs` entry in `langgraph.json`, which uses `./path/to/file.py:variable` form. It can name a compiled graph or a factory. Keep the entry's key as `agent`: the platform runs the graph named `agent`, and any other name fails the first turn with a 422 `Invalid assistant: 'agent'`.
- **Add dependencies.** Add them to `requirements.txt`. If you also keep a `pyproject.toml`, `requirements.txt` wins and `pyproject.toml` is ignored.
- **Move the folder.** `agents.yaml` sets `langgraph.framework.subdir: langgraph`. If you move this folder, or make it the root of its own repository, update or remove `subdir`.

Sessions end after 10 minutes without input. Send each turn within 10 minutes of the last.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `langgraph.framework is required for adapter "langgraph"` | Add the `langgraph.framework` block with `repo` and `repo_sha`. |
| `... repo_sha "main" must be a full 40-character commit SHA` | Pin an exact commit: `python scripts/pin_commit.py`. |
| `field "framework" is not a top-level flat field` | Nest `framework` under `langgraph:`. |
| Session fails to boot; no graph running | `langgraph.json` is missing or names the wrong graph. Run `pytest`, then `langgraph dev`. |
| `ModuleNotFoundError` at run time | Add the package to `requirements.txt`, push, re-pin. |
| Model authentication error, or the wrong endpoint | Check `HARNESS_INFERENCE_*` in `agents.yaml`; the base URL needs `/v1`. |
| Agent calls only `action_search` / `action_invoke` / `action_code` | Select 10 or fewer individual tools, or list them in `preload_tools`. |
| `permission rule tool ... must use its provider-qualified slug` | Use e.g. `exa_web_search`. |
| `... no GITHUB_TOKEN was delivered` | Your repository is private. See [Private repositories](#private-repositories). |
| `Run is terminal; create a new one` | The 10-minute idle timeout ended the session. Create a new one. |
| Session create fails on the name | Session names are unique per team. Remove the old session or change `name`. |

## Further reading

- [LangGraph application structure](https://docs.langchain.com/oss/python/langgraph/application-structure)
- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangChain MCP adapters](https://github.com/langchain-ai/langchain-mcp-adapters)
- [Model Context Protocol](https://modelcontextprotocol.io)
- The companion [CrewAI example](../crewai) in this repository

Contributing: [CONTRIBUTING.md](../CONTRIBUTING.md). Security: [SECURITY.md](https://github.com/digitalocean-labs/.github/blob/main/SECURITY.md). License: [Apache-2.0](../LICENSE).
