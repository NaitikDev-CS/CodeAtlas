from __future__ import annotations

from collections import defaultdict

from backend.app.analysis.base import ParsedProject, Relationship


def _resolve_target(
    raw_target: str,
    source_file: str,
    module_names: dict[str, str],
    symbol_names: dict[str, list[str]],
) -> str | None:
    target = raw_target.strip()
    if target in symbol_names:
        candidates = symbol_names[target]
        return candidates[0] if len(candidates) == 1 else None

    source_module = source_file.removesuffix(".py").replace("/", ".")
    if source_module.endswith(".__init__"):
        source_module = source_module.removesuffix(".__init__")
    source_package = source_module.rpartition(".")[0]

    candidates = [target, f"{source_package}.{target}", f"{target}.py"]
    for candidate in candidates:
        if candidate in module_names:
            return module_names[candidate]
        if candidate.endswith(".py") and candidate[:-3] in module_names:
            return module_names[candidate[:-3]]
    return None


def build_graph(parsed: ParsedProject) -> dict:
    nodes = [
        {
            "id": item["id"],
            "label": item["path"].split("/")[-1],
            "type": "file",
            "data": item,
        }
        for item in parsed.files
    ]
    nodes.extend(
        {
            "id": symbol.id,
            "label": symbol.name,
            "type": symbol.kind,
            "data": {
                "name": symbol.name,
                "kind": symbol.kind,
                "file": symbol.file,
                "line": symbol.line,
                "end_line": symbol.end_line,
                "parent_id": symbol.parent_id,
                **symbol.metadata,
            },
        }
        for symbol in parsed.symbols
    )

    module_names = {
        symbol.name: symbol.id
        for symbol in parsed.symbols
        if symbol.kind == "module"
    }
    symbol_names: dict[str, list[str]] = defaultdict(list)
    for symbol in parsed.symbols:
        symbol_names[symbol.name].append(symbol.id)
        symbol_names[f"{symbol.file.removesuffix('.py').replace('/', '.')}.{symbol.name}"].append(
            symbol.id
        )

    node_ids = {node["id"] for node in nodes}
    edges = []
    unresolved = []
    for relationship in parsed.relationships:
        target = relationship.target
        if target not in node_ids:
            source_symbol = next(
                (symbol for symbol in parsed.symbols if symbol.id == relationship.source),
                None,
            )
            source_file = source_symbol.file if source_symbol else ""
            target = _resolve_target(target, source_file, module_names, symbol_names) or target
        if target not in node_ids:
            unresolved.append(
                {
                    "source": relationship.source,
                    "target": relationship.target,
                    "kind": relationship.kind,
                    "line": relationship.line,
                    "confidence": "inferred",
                }
            )
            continue
        edges.append(
            {
                "id": f"{relationship.source}->{target}:{relationship.kind}",
                "source": relationship.source,
                "target": target,
                "kind": relationship.kind,
                "confidence": relationship.confidence,
                "line": relationship.line,
            }
        )

    return {"nodes": nodes, "edges": edges, "unresolved": unresolved}

