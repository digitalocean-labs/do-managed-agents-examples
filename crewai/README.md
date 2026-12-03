# CrewAI example for DigitalOcean Managed Agents

A ready-to-deploy [CrewAI](https://docs.crewai.com) Crew for DigitalOcean Managed Agents. Copy this repository, point `agents.yaml` at your copy, and you have a two-agent research Crew running in its own sandbox, with typed kickoff inputs and optional Action Gateway tools.

The Crew is a standard CrewAI application with **no platform-specific imports**. At session start the platform clones this repository at a pinned commit, installs `crewai/requirements.txt`, and imports the `crew` named in `crewai/crewai.json`. Each turn then becomes one `crew.kickoff(inputs=...)`, and the results stream back to `doctl` and the Console.

```
.
├── agents.yaml            # the agent spec you deploy (framework, inputs, model, tools)
├── crewai.json            # tells the platform where the Crew lives
├── requirements.txt       # installed at session boot
├── research_crew/
│   ├── crew.py            # the Crew: a Researcher and a Writer
│   └── tools.py           # Action Gateway tools, attached only when the session provides them
├── scripts/
│   ├── run_local.py       # run one turn locally, with the platform's input rules
│   └── pin_commit.py      # point agents.yaml at the commit you pushed
├── tests/test_crew.py     # offline checks for what fails a session at boot
└── .env.example           # local settings (copy to .env)
```

## Prerequisites

- A DigitalOcean account with Managed Agents access, and `doctl` with the `harness-runtime` commands.
- An OpenAI-compatible inference endpoint and API key, such as DigitalOcean Inference or OpenAI.
- Python 3.12 for local runs (the version in the `crewai` image).

## Quickstart

**1. Copy this repository.** Fork it or use it as a template, clone your copy, and work from this folder:

```sh
cd crewai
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

Cold start clones the repository, installs the dependencies, and checks the Crew before the session is ready.

**5. Talk to your Crew.**

```sh
doctl harness-runtime launch <session>                         # interactive
doctl harness-runtime prompt <session> "how coral reefs form"  # one headless turn
doctl harness-runtime logs <session>                           # replay the event stream
doctl harness-runtime remove <session>                         # clean up
```

The prompt text fills `topic`; everything else comes from the defaults in `agents.yaml`.

## Kickoff inputs

A CrewAI turn is a `Crew.kickoff(inputs={...})` call, and the `{placeholders}` in `research_crew/crew.py` are filled from those inputs. `agents.yaml` declares them under `crewai.inputs`:

```yaml
crewai:
  inputs:
    prompt_key: topic              # a turn's prompt text fills this input
    defaults:                      # merged under every turn
      audience: software engineers
      max_facts: 3
      include_sources: true
    schema:                        # every turn is checked against this
      topic:           {type: string, required: true}
      audience:        {type: string}
      max_facts:       {type: integer}
      include_sources: {type: boolean}
```

Inputs for a turn are merged as `defaults < the turn's inputs < {prompt_key: <prompt text>}`. With a schema declared, the platform rejects a bad turn with a 400 naming the input before it reaches your Crew. A misspelled name, a wrong type and a missing required input are all rejected this way. Types are `string`, `integer`, `number` and `boolean`.

`launch` and `prompt` send prompt text only. To set other inputs for a turn, call the session's input endpoint:

```sh
curl -sS -X POST "https://api.digitalocean.com/v2/agents/sessions/$SESSION_ID/input" \
  -H "Authorization: Bearer $DIGITALOCEAN_TOKEN" -H "Content-Type: application/json" \
  -d '{"text": "rust ownership", "inputs": {"audience": "students", "max_facts": 2, "include_sources": false}}'
```

It returns `{"run_id": "..."}` immediately; the output arrives on the event stream (`doctl harness-runtime logs`).

> **Known limit:** integers sent in a turn's `inputs` currently reach the Crew as floats (`2` renders as `2.0` in task text). Defaults from `agents.yaml` are unaffected. Declare an input as `string` if its exact text matters.

When you add a placeholder to the Crew, declare it in `schema` and either give it a default or send it on every turn. `pytest` catches a placeholder you forgot.

## Run it locally

```sh
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest
cp .env.example .env        # fill in HARNESS_INFERENCE_API_KEY; it also sets CREWAI_DISABLE_TELEMETRY=true

pytest                      # offline: no model calls
python scripts/run_local.py "how coral reefs form"
python scripts/run_local.py "rust ownership" --input audience=students --input max_facts=2
```

**Telemetry.** CrewAI sends anonymous usage data unless `CREWAI_DISABLE_TELEMETRY=true` is set. `agents.yaml` sets it under `env` for sessions, and `.env.example` sets it for local runs. The Crew does not enable `share_crew`. If you remove the setting, CrewAI may send usage data.

`run_local.py` builds the kickoff inputs from `agents.yaml` with the same merge rule and type checks the platform applies, so a turn that works locally works on the platform too.

## Action Gateway tools

DigitalOcean's Action Gateway gives your Crew governed access to hosted tools such as web search, web fetch and code execution. Credentials are brokered server-side and never reach your code or model. To give the researcher web search:

1. Uncomment the `tools` and `permissions` blocks in `agents.yaml`:

   ```yaml
   tools:
     - do.actions:
         tools: [exa_web_search]
         preload_tools: [exa_web_search]
   permissions:
     default: deny
     rules:
       - tool: do.actions/exa_web_search
         action: allow
   ```

2. Push, re-pin, and create a new session.

`requirements.txt` already installs `crewai-tools[mcp]`, the MCP client the Crew connects with.

The platform puts the session's gateway endpoint in `HARNESS_MCP_URL_DO_ACTIONS`, and `research_crew/tools.py` attaches it with CrewAI's `MCPServerAdapter`. No DigitalOcean library, token or egress entry is involved. Locally the variable is unset, so the Crew runs without tools.

- Every tool the Crew calls by name must be in **both** `tools` and `preload_tools`, and in `ACTION_GATEWAY_TOOLS` in `tools.py`. A tool that isn't preloaded doesn't appear by name; the Crew sees only the gateway's meta-tools (`action_search`, `action_invoke`, `action_code`).
- Slugs are provider-qualified: `exa_web_search`, not `web_search`.
- Use `allow` or `deny` rules. A Crew has no approval prompt, so `ask` lets the call through without asking.
- Don't attach gateway tools with `Agent(mcps=[MCPServerHTTP(...)])`. That path prefixes tool names with the endpoint URL and truncates them, so the model sees names ending in a hash.

## Private repositories

If your copy is private, the clone needs a GitHub credential. Add it under `secrets` in `agents.yaml`:

```yaml
secrets:
  GITHUB_TOKEN: oauth/github     # after `doctl harness-runtime auth github`
```

Or use a personal access token: declare `GITHUB_TOKEN: {source: tenantSecret}` and pass `--secret GITHUB_TOKEN=@path` at create. A fine-grained token with **Contents: Read** on the repository is enough. The token is sent as a header on the fetch only, and is never written into the repository URL or a git remote.

## Making it your own

- **Change the Crew.** Edit `research_crew/crew.py`: agents, tasks, `Process.hierarchical`, CrewAI's YAML-config `@CrewBase` style, your own tools. Keep exposing a constructed `Crew` as `crew`.
- **Rename the package.** Update the `crew` path in `crewai.json`, which uses `module:attr` form.
- **Add dependencies.** Add them to `requirements.txt`. Keep `crewai` pinned to the image's version (`1.15.11`); `crewai-tools` must match it exactly.
- **Move the folder.** `agents.yaml` sets `crewai.framework.subdir: crewai`. If you move this folder, or make it the root of its own repository, update or remove `subdir`.

Things the platform doesn't support for CrewAI yet:

- **`Task(human_input=True)`.** It blocks on console input, so the platform rejects the Crew at boot.
- **Approval steps mid-run.** There is no human-in-the-loop for CrewAI yet.
- **Conversation memory across turns.** Each turn is an independent kickoff unless your Crew configures memory itself.
- **Long idle gaps.** Sessions end after 10 minutes without input.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `crewai.framework.repo_sha "main" must be a full 40-character commit SHA` | Pin an exact commit: `python scripts/pin_commit.py`. |
| `field "framework" is not a top-level flat field` | Nest `framework` and `inputs` under `crewai:`. |
| Session fails to boot; no Crew running | `crewai.json` is missing or names the wrong `module:attr`. Run `pytest`. |
| `Template variable 'x' not found` | Placeholder `{x}` has no value. Declare it with a default, or send it in the turn. |
| `400 invalid inputs["x"]: ...` on a turn | The turn breaks `crewai.inputs.schema`. The message names the input and why. |
| Crew calls only `action_search` / `action_invoke` / `action_code` | The tool isn't in `preload_tools`. |
| `HARNESS_MCP_URL_DO_ACTIONS is set but crewai-tools[mcp] is not installed` | Add `crewai-tools[mcp]==1.15.11` back to `requirements.txt`, push, re-pin. |
| Model call fails or hits the wrong endpoint | Check `HARNESS_INFERENCE_*` in `agents.yaml`; the base URL needs `/v1`. |
| `... no GITHUB_TOKEN was delivered` | Your repository is private. See [Private repositories](#private-repositories). |
| `Run is terminal; create a new one` | The 10-minute idle timeout ended the session. Create a new one. |
| Session create fails on the name | Session names are unique per team. Remove the old session or change `name`. |

## Further reading

- [CrewAI documentation](https://docs.crewai.com)
- [CrewAI: MCP servers as tools](https://docs.crewai.com/en/mcp/overview)
- [Model Context Protocol](https://modelcontextprotocol.io)
- The companion [LangGraph example](../langgraph) in this repository

Contributing: [CONTRIBUTING.md](../CONTRIBUTING.md). Security: [SECURITY.md](https://github.com/digitalocean-labs/.github/blob/main/SECURITY.md). License: [Apache-2.0](../LICENSE).
