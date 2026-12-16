from __future__ import annotations

from collections import defaultdict


def analyze_insights(graph: dict) -> dict:
    adjacency: dict[str, set[str]] = defaultdict(set)
    incoming: dict[str, set[str]] = defaultdict(set)
    for edge in graph["edges"]:
        if edge["kind"] in {"imports", "calls", "inherits"}:
            adjacency[edge["source"]].add(edge["target"])
            incoming[edge["target"]].add(edge["source"])

    cycles: list[list[str]] = []
    visited: set[str] = set()
    active: list[str] = []
    active_set: set[str] = set()

    def visit(node: str) -> None:
        if node in active_set:
            start = active.index(node)
            cycles.append(active[start:] + [node])
            return
        if node in visited:
            return
        visited.add(node)
        active.append(node)
        active_set.add(node)
        for target in adjacency[node]:
            visit(target)
        active.pop()
        active_set.remove(node)

    for node in list(adjacency):
        visit(node)

    unique_cycles = {
        tuple(sorted(cycle[:-1]))
        for cycle in cycles
        if len(cycle) > 1
    }
    hotspots = sorted(
        (
            {
                "id": node,
                "incoming": len(incoming[node]),
                "outgoing": len(adjacency[node]),
                "score": len(incoming[node]) + len(adjacency[node]),
            }
            for node in set(adjacency) | set(incoming)
        ),
        key=lambda item: item["score"],
        reverse=True,
    )[:10]

    return {
        "circular_dependencies": [
            {
                "nodes": list(cycle),
                "explanation": "A dependency path returns to its starting component.",
            }
            for cycle in sorted(unique_cycles)
        ],
        "hotspots": hotspots,
        "metrics": {
            "node_count": len(graph["nodes"]),
            "edge_count": len(graph["edges"]),
            "unresolved_relationship_count": len(graph["unresolved"]),
            "cycle_count": len(unique_cycles),
        },
    }
