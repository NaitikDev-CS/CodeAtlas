from __future__ import annotations

import re
from collections import deque
from pathlib import Path
from typing import Iterable

from backend.app.analysis.base import Relationship


RELATIONSHIP_TYPES = {"imports", "calls", "inherits", "contains", "references"}


def node_by_id(analysis: dict, node_id: str) -> dict | None:
    return next((node for node in analysis["graph"]["nodes"] if node["id"] == node_id), None)


def file_nodes_for_symbol(node: dict) -> list[str]:
    file_path = node.get("data", {}).get("file") or node.get("data", {}).get("path")
    if not file_path:
        return []
    return [file_path]


def shortest_paths(
    graph: dict,
    start: str,
    targets: Iterable[str],
    direction: str,
    depth: int,
    relationship_types: set[str] | None = None,
) -> dict[str, list[list[dict]]]:
    allowed = relationship_types or RELATIONSHIP_TYPES
    adjacency: dict[str, list[dict]] = {}
    for edge in graph["edges"]:
        if edge["kind"] not in allowed:
            continue
        source = edge["source"]
        target = edge["target"]
        if direction in {"downstream", "both"}:
            adjacency.setdefault(source, []).append(edge)
        if direction in {"upstream", "both"}:
            adjacency.setdefault(target, []).append({
                **edge,
                "_reverse": True,
                "source": target,
                "target": source,
            })

    target_set = set(targets)
    paths: dict[str, list[list[dict]]] = {target: [] for target in target_set}
    queue: deque[tuple[str, list[dict]]] = deque([(start, [])])
    visited_depth = {start: 0}
    while queue:
        current, path = queue.popleft()
        current_depth = visited_depth[current]
        if current_depth >= depth:
            continue
        for edge in adjacency.get(current, []):
            next_node = edge["target"]
            new_path = path + [edge]
            if next_node in target_set and len(paths[next_node]) < 3:
                paths[next_node].append(new_path)
            if next_node not in visited_depth or len(new_path) < visited_depth[next_node]:
                visited_depth[next_node] = len(new_path)
                queue.append((next_node, new_path))
    return paths


def analyze_component(
    analysis: dict,
    component_id: str,
    depth: int = 3,
    direction: str = "both",
    relationship_types: list[str] | None = None,
) -> dict:
    if depth < 1 or depth > 8:
        raise ValueError("Traversal depth must be between 1 and 8")
    if direction not in {"both", "upstream", "downstream"}:
        raise ValueError("Direction must be both, upstream, or downstream")

    graph = analysis["graph"]
    selected = node_by_id(analysis, component_id)
    if not selected:
        raise ValueError("Component not found")
    allowed = set(relationship_types or RELATIONSHIP_TYPES)

    direct_downstream: set[str] = set()
    direct_upstream: set[str] = set()
    for edge in graph["edges"]:
        if edge["kind"] not in allowed:
            continue
        if edge["source"] == component_id:
            direct_downstream.add(edge["target"])
        if edge["target"] == component_id:
            direct_upstream.add(edge["source"])

    downstream_targets = direct_downstream
    upstream_targets = direct_upstream
    downstream_paths: dict[str, list[list[dict]]] = {}
    upstream_paths: dict[str, list[list[dict]]] = {}

    if direction in {"both", "downstream"}:
        all_downstream = {component_id}
        queue: deque[tuple[str, int]] = deque([(component_id, 0)])
        while queue:
            current, current_depth = queue.popleft()
            if current_depth >= depth:
                continue
            for edge in graph["edges"]:
                if edge["kind"] not in allowed or edge["source"] != current:
                    continue
                target = edge["target"]
                if target not in all_downstream:
                    all_downstream.add(target)
                    downstream_targets.add(target)
                    queue.append((target, current_depth + 1))
        downstream_paths = shortest_paths(
            graph, component_id, downstream_targets - {component_id},
            "downstream", depth, allowed,
        )

    if direction in {"both", "upstream"}:
        all_upstream = {component_id}
        queue = deque([(component_id, 0)])
        while queue:
            current, current_depth = queue.popleft()
            if current_depth >= depth:
                continue
            for edge in graph["edges"]:
                if edge["kind"] not in allowed or edge["target"] != current:
                    continue
                source = edge["source"]
                if source not in all_upstream:
                    all_upstream.add(source)
                    upstream_targets.add(source)
                    queue.append((source, current_depth + 1))
        upstream_paths = shortest_paths(
            graph, component_id, upstream_targets - {component_id},
            "upstream", depth, allowed,
        )

    direct_ids = direct_downstream | direct_upstream
    indirect_ids = (downstream_targets | upstream_targets) - direct_ids - {component_id}
    nodes = {node["id"]: node for node in graph["nodes"]}
    findings = []
    affected_ids: set[str] = set()

    for node_id in sorted(direct_ids):
        node = nodes.get(node_id)
        if not node:
            continue
        affected_ids.add(node_id)
        relationship_path = downstream_paths.get(node_id) or upstream_paths.get(node_id) or []
        edge = relationship_path[0][0] if relationship_path else next(
            (edge for edge in graph["edges"] if (
                edge["source"] == node_id and edge["target"] == component_id
            ) or (
                edge["source"] == component_id and edge["target"] == node_id
            )),
            None,
        )
        findings.append({
            "component_id": node_id,
            "component_name": node["label"],
            "component_type": node["type"],
            "file": node["data"].get("file") or node["data"].get("path"),
            "line": node["data"].get("line"),
            "end_line": node["data"].get("end_line"),
            "impact_type": "direct",
            "category": "functional" if edge and edge["kind"] == "calls" else "architectural",
            "confidence": edge["confidence"] if edge else "inferred",
            "severity": "high",
            "relationship_path": relationship_path[0] if relationship_path else ([edge] if edge else []),
            "explanation": "This component has a direct static relationship with the selected component.",
        })

    for node_id in sorted(indirect_ids):
        node = nodes.get(node_id)
        if not node:
            continue
        affected_ids.add(node_id)
        path = downstream_paths.get(node_id) or upstream_paths.get(node_id) or []
        findings.append({
            "component_id": node_id,
            "component_name": node["label"],
            "component_type": node["type"],
            "file": node["data"].get("file") or node["data"].get("path"),
            "line": node["data"].get("line"),
            "end_line": node["data"].get("end_line"),
            "impact_type": "indirect",
            "category": "architectural",
            "confidence": "confirmed" if path and all(edge["confidence"] == "confirmed" for edge in path) else "inferred",
            "severity": "medium",
            "relationship_path": path[0] if path else [],
            "explanation": "This component is reachable through one or more dependency relationships.",
        })

    test_files = sorted({
        node["data"].get("file") or node["data"].get("path")
        for node in graph["nodes"]
        if node["type"] == "file"
        and ("/test" in (node["data"].get("path") or "").lower()
             or "/tests" in (node["data"].get("path") or "").lower()
             or (node["data"].get("path") or "").lower().startswith("test")
             or (node["data"].get("path") or "").lower().endswith("_test.py"))
    } - {None})
    related_tests = []
    selected_file = selected["data"].get("file") or selected["data"].get("path")
    for test_file in test_files:
        stem = Path(test_file).stem
        related = bool(selected_file and (
            Path(selected_file).stem.lower() in stem.lower()
            or stem.lower().replace("test_", "") in (selected["label"].lower())
        ))
        related_tests.append({
            "file": test_file,
            "component_name": stem,
            "relationship": "name_related" if related else "potential_test",
            "confidence": "confirmed" if related else "potential",
        })

    return {
        "selected": selected,
        "summary": {
            "direct_count": len(direct_ids),
            "indirect_count": len(indirect_ids),
            "affected_count": len(affected_ids),
            "test_count": len(related_tests),
            "path_count": sum(len(path_list) for path_list in downstream_paths.values()) + sum(len(path_list) for path_list in upstream_paths.values()),
        },
        "affected": [
            {
                **finding,
                "relationship_path": finding["relationship_path"],
            }
            for finding in findings
        ],
        "direct_ids": sorted(direct_ids),
        "indirect_ids": sorted(indirect_ids),
        "paths": {
            "downstream": downstream_paths,
            "upstream": upstream_paths,
        },
        "tests": related_tests,
        "limitations": [
            "Dynamic dispatch and runtime dependency injection cannot be confirmed statically.",
            "Only resolved static relationships are treated as established.",
        ],
    }


def analyze_scenario(analysis: dict, component_id: str, description: str, category: str) -> dict:
    impact = analyze_component(analysis, component_id, depth=4)
    normalized = description.lower().strip()
    risk_signals = {
        "remove": "Removal may break direct callers and public interface users.",
        "change": "A signature, behavior, or implementation change may invalidate current assumptions.",
        "replace": "Replacement can alter contracts and dependency boundaries.",
        "move": "Moving components can change imports and package boundaries.",
        "merge": "Merging responsibilities can increase coupling and ambiguity.",
    }
    risks = [message for keyword, message in risk_signals.items() if keyword in normalized]
    if not risks:
        risks = ["The hypothetical change is not backed by a parsed code diff and could affect existing contracts."]
    return {
        "hypothetical": True,
        "component_id": component_id,
        "description": description,
        "category": category,
        "impact": impact,
        "breaking_changes": [
            {
                "title": "Potential contract change",
                "evidence": finding["explanation"],
                "component_id": finding["component_id"],
                "confidence": "hypothesis",
            }
            for finding in impact["affected"][:12]
        ],
        "risks": risks,
        "recommendations": [
            "Review and test each direct dependent before changing the public contract.",
            "Preserve the current interface until callers have been migrated.",
            "Run focused tests for direct dependants and representative integration paths.",
        ],
    }


def parse_change_set(diff_text: str) -> dict:
    files: list[dict] = []
    current: dict | None = None
    hunk_pattern = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
    symbol_pattern = re.compile(
        r"^\+\s*(?:async\s+)?(?:def|class)\s+([A-Za-z_][A-Za-z0-9_]*)|"
        r"^\+\s*(?:export\s+)?(?:async\s+)?(?:function|class)\s+([A-Za-z_][A-Za-z0-9_]*)"
    )
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            if current:
                files.append(current)
            parts = line.split()
            path = parts[3][2:] if len(parts) >= 4 and parts[3].startswith("b/") else "unknown"
            current = {"file": path, "status": "modified", "symbols": [], "lines": []}
        elif line.startswith("new file mode ") and current:
            current["status"] = "added"
        elif line.startswith("deleted file mode ") and current:
            current["status"] = "deleted"
        elif current:
            match = hunk_pattern.match(line)
            if match:
                current["lines"].append({"old": int(match.group(1)), "new": int(match.group(2))})
            symbol_match = symbol_pattern.search(line)
            if symbol_match:
                symbol = symbol_match.group(1) or symbol_match.group(2)
                if symbol not in current["symbols"]:
                    current["symbols"].append(symbol)
    if current:
        files.append(current)
    return {
        "files": files,
        "summary": {
            "file_count": len(files),
            "added": sum(item["status"] == "added" for item in files),
            "deleted": sum(item["status"] == "deleted" for item in files),
            "modified": sum(item["status"] == "modified" for item in files),
            "changed_symbol_count": sum(len(item["symbols"]) for item in files),
        },
    }


def analyze_change_set(analysis: dict, diff_text: str) -> dict:
    change_set = parse_change_set(diff_text)
    graph = analysis["graph"]
    findings = []
    all_affected = set()
    for changed_file in change_set["files"]:
        matching_nodes = [
            node for node in graph["nodes"]
            if node["type"] == "file"
            and node["data"].get("path") == changed_file["file"]
        ]
        for node in matching_nodes:
            try:
                impact = analyze_component(analysis, node["id"], depth=3)
            except ValueError:
                continue
            all_affected.update(impact["direct_ids"])
            all_affected.update(impact["indirect_ids"])
            findings.append({
                "file": changed_file["file"],
                "status": changed_file["status"],
                "symbols": changed_file["symbols"],
                "direct_count": impact["summary"]["direct_count"],
                "indirect_count": impact["summary"]["indirect_count"],
                "test_count": impact["summary"]["test_count"],
            })
    return {
        "change_set": change_set,
        "findings": findings,
        "affected_component_ids": sorted(all_affected),
        "summary": {
            "changed_file_count": change_set["summary"]["file_count"],
            "affected_component_count": len(all_affected),
        },
    }
