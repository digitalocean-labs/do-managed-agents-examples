"""Offline checks for the things that fail a Managed Agents session at boot.

No model is called: the LLM client is built with dummy settings and never
invoked. Run with `pytest`.
"""

from __future__ import annotations

import importlib
import json
import re
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_-]*)\}")
TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool}


@pytest.fixture(scope="module")
def spec() -> dict:
    return yaml.safe_load((ROOT / "agents.yaml").read_text())


@pytest.fixture(scope="module")
def crew(monkeypatch_module):
    ref = json.loads((ROOT / "crewai.json").read_text())["crew"]
    module_name, _, attr = ref.partition(":")
    return getattr(importlib.import_module(module_name), attr)


@pytest.fixture(scope="module")
def monkeypatch_module():
    mp = pytest.MonkeyPatch()
    mp.setenv("HARNESS_INFERENCE_BASE_URL", "http://127.0.0.1:9/v1")
    mp.setenv("HARNESS_INFERENCE_MODEL", "test-model")
    mp.setenv("HARNESS_INFERENCE_API_KEY", "test-key")
    mp.delenv("HARNESS_MCP_URL_DO_ACTIONS", raising=False)
    yield mp
    mp.undo()


def placeholders(crew) -> set[str]:
    texts = []
    for a in crew.agents:
        texts += [a.role, a.goal, a.backstory]
    for t in crew.tasks:
        texts += [t.description, t.expected_output]
    return {name for text in texts for name in PLACEHOLDER.findall(text or "")}


def test_crewai_json_names_a_crew(crew):
    from crewai import Crew

    assert isinstance(crew, Crew), "crewai.json must name a constructed Crew, not a factory"


def test_no_task_uses_human_input(crew):
    bad = [t.description[:40] for t in crew.tasks if getattr(t, "human_input", False)]
    assert not bad, f"Task.human_input=True is rejected at boot: {bad}"


def test_framework_block_is_scoped(spec):
    assert spec["agent"] == "crewai"
    assert "framework" not in spec and "inputs" not in spec, "nest framework/inputs under crewai:"
    fw = spec["crewai"]["framework"]
    assert fw["repo"].startswith("https://github.com/")
    assert re.fullmatch(r"[0-9a-f]{40}", str(fw["repo_sha"])), "repo_sha must be a full commit SHA"


def test_every_placeholder_is_declared(spec, crew):
    schema = spec["crewai"]["inputs"]["schema"]
    missing = placeholders(crew) - set(schema)
    assert not missing, f"declare these in crewai.inputs.schema: {sorted(missing)}"


def test_every_placeholder_is_always_filled(spec, crew):
    inputs = spec["crewai"]["inputs"]
    filled = set(inputs.get("defaults") or {}) | {inputs["prompt_key"]}
    unfilled = placeholders(crew) - filled
    assert not unfilled, f"give these a default or a prompt_key: {sorted(unfilled)}"


def test_inputs_declaration_is_valid(spec):
    inputs = spec["crewai"]["inputs"]
    schema = inputs["schema"]
    assert schema[inputs["prompt_key"]]["type"] == "string", "prompt_key must name a string input"
    for name, decl in schema.items():
        assert decl["type"] in TYPES, f"{name}: type must be one of {sorted(TYPES)}"
    for name, value in (inputs.get("defaults") or {}).items():
        assert name in schema, f"default {name} is not declared in the schema"
        want = schema[name]["type"]
        ok = isinstance(value, TYPES[want]) and not (want != "boolean" and isinstance(value, bool))
        assert ok, f"default {name}={value!r} is not a {want}"


def test_telemetry_is_disabled(spec):
    assert str(spec["env"]["CREWAI_DISABLE_TELEMETRY"]).lower() == "true"


def test_crewai_tools_matches_crewai_pin():
    pins = dict(re.findall(r"(?m)^#?\s*(crewai(?:-tools)?)(?:\[\w+\])?==(\S+)", (ROOT / "requirements.txt").read_text()))
    if "crewai-tools" in pins:
        assert pins["crewai-tools"] == pins["crewai"], "crewai-tools must match the crewai pin exactly"


def test_turn_merge_rule(spec):
    from run_local import build_inputs

    got = build_inputs(spec, "rust ownership", ["audience=students", "max_facts=2", "include_sources=false"])
    assert got == {"topic": "rust ownership", "audience": "students", "max_facts": 2, "include_sources": False}

    got = build_inputs(spec, "coral reefs", [])
    assert got["topic"] == "coral reefs" and got["max_facts"] == 3


@pytest.mark.parametrize("pair", ["topc=x", "max_facts=2.5", "include_sources=yes"])
def test_bad_turn_inputs_are_rejected(spec, pair):
    from run_local import build_inputs

    with pytest.raises(SystemExit, match="invalid inputs"):
        build_inputs(spec, "x", [pair])
