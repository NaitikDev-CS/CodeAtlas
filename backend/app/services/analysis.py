from __future__ import annotations

from pathlib import Path

from backend.app.analysis.engine import AnalysisEngine
from backend.app.analysis.graph import build_graph
from backend.app.analysis.insights import analyze_insights
from backend.app.analysis.quality import analyze_quality


def analyze_project(root: Path) -> dict:
    parsed = AnalysisEngine().analyze(root)
    graph = build_graph(parsed)
    insights = analyze_insights(graph)
    quality = analyze_quality(root)
    return {
        "project": {
            "file_count": len(parsed.files),
            "symbol_count": len(parsed.symbols),
            "languages": sorted({item["language"] for item in parsed.files}),
        },
        "graph": graph,
        "insights": insights,
        "quality": quality,
        "warnings": parsed.warnings,
        "overview": {
            "entry_points": [
                node["data"]["path"] for node in graph["nodes"]
                if node["type"] == "file" and node["data"].get("path", "").endswith(("main.py", "index.ts", "index.js"))
            ],
            "largest_files": sorted(
                [
                    {"file": item["path"], "lines": item["line_count"]}
                    for item in parsed.files
                ],
                key=lambda item: item["lines"],
                reverse=True,
            )[:10],
        },
    }
