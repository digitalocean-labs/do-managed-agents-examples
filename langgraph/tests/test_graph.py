"""Offline checks for the things that fail a Managed Agents session at boot.

No model is called: the LLM client is built with dummy settings and never
invoked. Run with `pytest`.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setenv("HARNESS_INFERENCE_BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("HARNESS_INFERENCE_MODEL", "test-model")
    monkeypatch.setenv("HARNESS_INFERENCE_API_KEY", "test-key")
    monkeypatch.delenv("HARNESS_MCP_URL_DO_ACTIONS", raising=False)


@pytest.fixture(scope="module")
def spec() -> dict:
    return yaml.safe_load((ROOT / "agents.yaml").read_text())


def load_graph_ref(ref: str):
    """Resolve a langgraph.json graphs entry, as the Agent Server does."""
    path, _, attr = ref.partition(":")
    module_spec = importlib.util.spec_from_file_location("graph_under_test", ROOT / path)
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[module_spec.name] = module
    module_spec.loader.exec_module(module)
    return getattr(module, attr)


def test_langgraph_json_resolves_to_a_graph():
    manifest = json.loads((ROOT / "langgraph.json").read_text())
    assert manifest["graphs"], "langgraph.json needs at least one graphs entry"
    for name, ref in manifest["graphs"].items():
        target = load_graph_ref(ref)
        graph = asyncio.run(target()) if asyncio.iscoroutinefunction(target) else target
        assert hasattr(graph, "astream"), f"{name}: {ref} must be a compiled graph or a factory"
        assert "messages" in graph.get_input_jsonschema()["properties"], "state needs a messages key"


def test_graph_is_named_agent():
    # The platform runs the graph named "agent" and any other name fails the
    # first turn with a 422. Remove this test once
    # the platform runs whichever single graph langgraph.json defines.
    manifest = json.loads((ROOT / "langgraph.json").read_text())
    assert list(manifest["graphs"]) == ["agent"]


def test_graph_shape():
    from my_agent.agent import make_graph

    graph = asyncio.run(make_graph())
    nodes = set(graph.get_graph().nodes)
    assert {"agent", "tools"} <= nodes


def test_framework_block_is_scoped(spec):
    assert spec["agent"] == "langgraph"
    assert "framework" not in spec, "nest framework under langgraph:"
    assert "crewai" not in spec, "crewai: is rejected on a langgraph spec"
    fw = spec["langgraph"]["framework"]
    assert fw["repo"].startswith("https://github.com/")
    assert re.fullmatch(r"[0-9a-f]{40}", str(fw["repo_sha"])), "repo_sha must be a full commit SHA"


def test_secrets_stay_out_of_env(spec):
    leaked = [k for k in spec.get("env") or {} if re.search(r"KEY|TOKEN|SECRET|PASSWORD", k)]
    assert not leaked, f"move these to secrets: {leaked}"
