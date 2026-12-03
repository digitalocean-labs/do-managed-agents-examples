# DigitalOcean Managed Agents examples

Sample agents for DigitalOcean Managed Agents. Each example is a standard framework application with no platform-specific imports. At session start the platform clones your copy of this repository at a pinned commit, installs the example's `requirements.txt`, and runs it in its own sandbox.

| Example | Framework | What it is |
|---|---|---|
| [`crewai/`](crewai) | [CrewAI](https://docs.crewai.com) | A CrewAI research crew with typed kickoff inputs and optional Action Gateway tools. |
| [`langgraph/`](langgraph) | [LangGraph](https://docs.langchain.com/oss/python/langgraph) | A LangGraph tool-calling agent with human-in-the-loop `interrupt()` and optional Action Gateway tools. |

## Use this template

Click "Use this template" to get your own copy. Follow each example's README to run it as a Managed Agents session.

Each example is self-contained, and its `agents.yaml` already sets `framework.subdir` to its folder:

```sh
cd crewai        # or: cd langgraph
python scripts/pin_commit.py
doctl harness-runtime validate agents.yaml
```

## Layout

```
.
├── crewai/         # CrewAI example: agents.yaml, crewai.json, research_crew/, tests, scripts
├── langgraph/      # LangGraph example: agents.yaml, langgraph.json, my_agent/, tests, scripts
└── .github/        # CI: runs each example's offline tests
```

## Sample code notice

This is sample code, provided "as is", without warranty and without support or SLA.

## Third-party packages

This repo does not include third-party packages. You install them from PyPI under their own licenses and are responsible for them.

## Telemetry

The examples disable CrewAI usage telemetry (`CREWAI_DISABLE_TELEMETRY=true`) and do not enable `share_crew`. If you remove that setting, CrewAI may send anonymous usage data.

## Reporting bugs

Open a [GitHub Issue](https://github.com/digitalocean-labs/do-managed-agents-examples/issues). Issues are reviewed on a best-effort basis, with no SLA or support commitment. Do not include secrets, API keys or customer data. Report security issues as described in [SECURITY.md](https://github.com/digitalocean-labs/.github/blob/main/SECURITY.md), not in a public issue.

## Contributions

We do not accept outside pull requests. Maintainers: see [CONTRIBUTING.md](CONTRIBUTING.md) for how to set up, run the tests and add a new example.

## License

Licensed under the Apache License, see [LICENSE](LICENSE) for details. There are third party dependencies, see [NOTICE](NOTICE) for details.
