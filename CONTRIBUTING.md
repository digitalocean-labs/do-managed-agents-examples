# Contributing

Thank you for your interest in this repository. It holds example agents for DigitalOcean Managed Agents. Each example is a self-contained folder (`crewai/`, `langgraph/`) with its own `agents.yaml`, `requirements.txt`, tests and README.

## Report a bug or request a change

Open a [GitHub Issue](https://github.com/digitalocean-labs/do-managed-agents-examples/issues) and describe what you expected, what happened, and the steps to reproduce it. Issues are reviewed on a best-effort basis, with no SLA or support commitment. Do not include secrets, API keys or customer data.

We do not accept outside pull requests. Open an issue instead.

Report security issues as described in [SECURITY.md](https://github.com/digitalocean-labs/.github/blob/main/SECURITY.md), not in a public issue.

The rest of this file is for maintainers.

By contributing, you agree that your contribution is licensed under the [Apache License, Version 2.0](LICENSE).

## Set up

1. Clone the repository.
2. Pick the example you are changing and create a Python 3.12 virtual environment inside its folder. Python 3.12 is the version in the Managed Agents images and the version CI uses.

```sh
cd crewai        # or: cd langgraph
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt pytest
```

The `langgraph` tests need only `requirements.txt`. CI also installs the LangGraph CLI, which the platform image ships; it is optional for local work:

```sh
pip install "langgraph-cli[inmem]==0.4.31"
```

3. Copy `.env.example` to `.env` if you want to run the example locally against a model endpoint. `.env` is git-ignored. Never commit keys, tokens or other credentials.

## Run the tests

The tests are offline. They make no model calls and need no credentials. Run them from inside the example folder:

```sh
cd crewai
pytest
```

```sh
cd langgraph
pytest
```

CI runs the same install and `pytest` for each example on every push and pull request (`.github/workflows/ci.yml`).

## Open a pull request

1. Create a branch from `main`.
2. Keep the change focused on one example, or one topic, per pull request.
3. Run `pytest` in each example you touched and make sure it passes.
4. Update the example's README and `agents.yaml` comments if behaviour or configuration changes.
5. Open a pull request against `main` and describe what changed and why.

Dependency versions are pinned deliberately. In `crewai/requirements.txt`, `crewai` and `crewai-tools` must stay on the same version, and a test enforces it. Change both in the same pull request.

## Add a new example

A new example lives in its own top-level folder named after the framework, for example `myframework/`.

1. Make it self-contained. It must not import from or depend on files in another example folder. It needs its own:
   - `agents.yaml`
   - `requirements.txt`
   - `README.md`
   - `tests/` with offline tests that check what would fail a session at boot
   - `.env.example`, if it reads local settings
2. Set `<framework>.framework.subdir` in its `agents.yaml` to the folder name, so a copy of this repository deploys the right folder. Keep `repo` and `repo_sha` as the CHANGE ME placeholders.
3. Use no platform-specific imports in the application code. It must be a standard application for its framework.
4. Add a row to the example table in the root [README.md](README.md), and add the folder to the layout listing there.
5. Add the folder name to the `matrix.example` list in `.github/workflows/ci.yml`. If the image installs extra tools before the session install, mirror that in a step that runs only for that example.
6. Add a `pip` entry for the folder to `.github/dependabot.yaml`.
7. End the example README with the same Contributing, Security and License pointer line the other examples use.
