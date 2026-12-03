"""Run one turn of the Crew on your machine, the way Managed Agents would.

    python scripts/run_local.py "how coral reefs form"
    python scripts/run_local.py "rust ownership" --input audience=students --input max_facts=2

Settings come from .env (copy .env.example). The kickoff inputs are built from
agents.yaml's crewai.inputs with the platform's merge rule:

    defaults < --input values < {prompt_key: <prompt text>}

and --input values are checked against the declared schema, so a typo or a
wrong type fails here the same way a turn would fail on the platform.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


def coerce(name: str, raw: str, decl: dict) -> object:
    kind = decl.get("type", "string")
    try:
        if kind == "integer":
            return int(raw)
        if kind == "number":
            return float(raw)
        if kind == "boolean":
            if raw.lower() not in ("true", "false"):
                raise ValueError(raw)
            return raw.lower() == "true"
        return raw
    except ValueError:
        sys.exit(f'invalid inputs["{name}"]: declared {kind}, got {raw!r}')


def build_inputs(spec: dict, text: str, pairs: list[str]) -> dict:
    decl = (spec.get("crewai") or {}).get("inputs") or {}
    schema = decl.get("schema") or {}
    prompt_key = decl.get("prompt_key") or "input"

    inputs = dict(decl.get("defaults") or {})
    for pair in pairs:
        name, sep, raw = pair.partition("=")
        if not sep:
            sys.exit(f"--input {pair!r}: expected name=value")
        if schema and name not in schema:
            sys.exit(f'invalid inputs["{name}"]: not declared in the agent\'s inputs.schema')
        inputs[name] = coerce(name, raw, schema.get(name, {}))
    if text:
        inputs[prompt_key] = text

    for name, d in schema.items():
        if d.get("required") and name not in inputs:
            sys.exit(f'invalid inputs["{name}"]: required by the agent\'s inputs.schema')
    return inputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("text", nargs="?", default="", help="the turn's prompt text")
    parser.add_argument("--input", action="append", default=[], metavar="NAME=VALUE")
    parser.add_argument("--spec", default=str(ROOT / "agents.yaml"))
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    sys.path.insert(0, str(ROOT))

    spec = yaml.safe_load(Path(args.spec).read_text())
    inputs = build_inputs(spec, args.text, args.input)
    print(f"kickoff inputs: {json.dumps(inputs)}\n", file=sys.stderr)

    from research_crew.crew import crew

    result = crew.kickoff(inputs=inputs)
    print(result.raw)


if __name__ == "__main__":
    main()
