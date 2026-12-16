import asyncio
from pathlib import Path

import httpx
import pytest

from backend.app.analysis.engine import AnalysisEngine
from backend.app.analysis.graph import build_graph
from backend.app.analysis.insights import analyze_insights
from backend.app.analysis.quality import analyze_quality
from backend.app.services.impact import analyze_component, analyze_scenario, parse_change_set, analyze_change_set
from backend.app.services.ai import AIProviderError, answer_question
from backend.app.services.ai_providers import AIProviderConfig


def test_python_parser_extracts_symbols_and_relationships(tmp_path: Path) -> None:
    (tmp_path / "models.py").write_text(
        "class Model:\n"
        "    def save(self):\n"
        "        return True\n",
        encoding="utf-8",
    )
    (tmp_path / "service.py").write_text(
        "from models import Model\n"
        "class Service(Model):\n"
        "    def run(self):\n"
        "        return Model().save()\n",
        encoding="utf-8",
    )

    parsed = AnalysisEngine().analyze(tmp_path)
    graph = build_graph(parsed)

    assert {node["type"] for node in graph["nodes"]} >= {"module", "class", "method"}
    assert any(
        edge["kind"] == "imports"
        and edge["source"] == "file:service.py"
        and edge["target"] == "class:models.py:Model:1"
        for edge in graph["edges"]
    )
    assert any(edge["kind"] == "inherits" for edge in graph["edges"])
    assert any(edge["kind"] == "calls" for edge in graph["edges"])


def test_circular_dependency_detection() -> None:
    graph = {
        "nodes": [{"id": "a"}, {"id": "b"}, {"id": "c"}],
        "edges": [
            {"source": "a", "target": "b", "kind": "imports"},
            {"source": "b", "target": "a", "kind": "imports"},
            {"source": "a", "target": "c", "kind": "calls"},
        ],
        "unresolved": [],
    }

    insights = analyze_insights(graph)

    assert insights["metrics"]["cycle_count"] == 1
    assert insights["circular_dependencies"][0]["nodes"] == ["a", "b"]


def test_malformed_python_is_reported_without_aborting(tmp_path: Path) -> None:
    (tmp_path / "broken.py").write_text("def broken(:\n", encoding="utf-8")

    parsed = AnalysisEngine().analyze(tmp_path)

    assert parsed.warnings
    assert parsed.files[0]["path"] == "broken.py"


def test_typescript_parser_extracts_symbols(tmp_path: Path) -> None:
    (tmp_path / "service.ts").write_text(
        "export class Service {\n"
        "  run(): string { return 'ok'; }\n"
        "}\n",
        encoding="utf-8",
    )

    parsed = AnalysisEngine().analyze(tmp_path)

    assert parsed.files[0]["language"] == "TypeScript"
    assert any(symbol.kind == "class" for symbol in parsed.symbols)


def test_quality_finds_complexity_and_credentials(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text(
        "API_KEY = 'super-secret-token-value'\n"
        "def complex(value):\n"
        "    if value:\n"
        "        for item in value:\n"
        "            if item:\n"
        "                while item:\n"
        "                    item -= 1\n"
        "    return value\n",
        encoding="utf-8",
    )

    quality = analyze_quality(tmp_path)

    assert any(finding["category"] == "security" for finding in quality["findings"])
    assert quality["summary"]["critical"] >= 1


def test_ai_provider_timeout_is_reported(monkeypatch) -> None:
    class TimeoutClient:
        def __init__(self, timeout: httpx.Timeout) -> None:
            assert timeout.read == 120.0

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback) -> None:
            return None

        async def post(self, *args, **kwargs):
            raise httpx.ReadTimeout("request timed out")

    monkeypatch.setattr("backend.app.services.ai.httpx.AsyncClient", TimeoutClient)

    with pytest.raises(AIProviderError, match="provider timed out"):
        asyncio.run(
            answer_question(
                {},
                "hello",
                "project",
                None,
                provider_config=AIProviderConfig(
                    provider="custom",
                    base_url="https://provider.example/v1",
                    model="test-model",
                    api_key=None,
                    custom_is_free=False,
                ),
            )
        )


def test_direct_and_indirect_impact_traversal() -> None:
    analysis = {
        "graph": {
            "nodes": [
                {"id": "a", "label": "A", "type": "function", "data": {"file": "a.py"}},
                {"id": "b", "label": "B", "type": "function", "data": {"file": "b.py"}},
                {"id": "c", "label": "C", "type": "function", "data": {"file": "c.py"}},
                {"id": "d", "label": "D", "type": "function", "data": {"file": "d.py"}},
            ],
            "edges": [
                {"id": "ab", "source": "a", "target": "b", "kind": "calls", "confidence": "confirmed"},
                {"id": "bc", "source": "b", "target": "c", "kind": "calls", "confidence": "confirmed"},
                {"id": "ca", "source": "c", "target": "a", "kind": "calls", "confidence": "confirmed"},
            ],
            "unresolved": [],
        },
        "quality": {"findings": []},
    }

    report = analyze_component(analysis, "a", depth=3, direction="downstream")

    assert report["summary"]["direct_count"] == 2
    assert "b" in report["direct_ids"]
    assert "c" in report["direct_ids"]
    assert "a" not in report["indirect_ids"]


def test_depth_limit_and_duplicate_paths() -> None:
    analysis = {
        "graph": {
            "nodes": [
                {"id": str(index), "label": str(index), "type": "function", "data": {"file": f"{index}.py"}}
                for index in range(5)
            ],
            "edges": [
                {"id": "01", "source": "0", "target": "1", "kind": "calls", "confidence": "confirmed"},
                {"id": "12", "source": "1", "target": "2", "kind": "calls", "confidence": "confirmed"},
                {"id": "23", "source": "2", "target": "3", "kind": "calls", "confidence": "confirmed"},
                {"id": "13", "source": "1", "target": "3", "kind": "calls", "confidence": "confirmed"},
            ],
            "unresolved": [],
        },
        "quality": {"findings": []},
    }

    report = analyze_component(analysis, "0", depth=1, direction="downstream")

    assert "3" not in report["direct_ids"]
    assert "3" not in report["indirect_ids"]
    assert len(report["paths"]["downstream"].get("3", [])) <= 3


def test_scenario_is_marked_hypothetical() -> None:
    analysis = {
        "graph": {
            "nodes": [{"id": "a", "label": "A", "type": "class", "data": {"file": "a.py"}}],
            "edges": [],
            "unresolved": [],
        },
        "quality": {"findings": []},
    }

    scenario = analyze_scenario(analysis, "a", "Remove this module", "removal")

    assert scenario["hypothetical"] is True
    assert scenario["risks"]


def test_change_set_parser_and_symbol_mapping() -> None:
    diff = (
        "diff --git a/service.py b/service.py\n"
        "--- a/service.py\n"
        "+++ b/service.py\n"
        "@@ -10,2 +10,3 @@\n"
        "-def old_name():\n"
        "+def new_name():\n"
        "+    return True\n"
    )

    parsed = parse_change_set(diff)

    assert parsed["summary"]["file_count"] == 1
    assert parsed["files"][0]["symbols"] == ["new_name"]
