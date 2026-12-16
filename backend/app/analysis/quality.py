from __future__ import annotations

import ast
import hashlib
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

SECRET_PATTERNS = [
    ("hardcoded-secret", re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*[=:]\s*[\"'][^\"']{8,}[\"']")),
    ("private-key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]


def _complexity(node: ast.AST) -> int:
    return 1 + sum(
        isinstance(child, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.BoolOp))
        + (isinstance(child, ast.IfExp))
        for child in ast.walk(node)
    )


def _line_range(node: ast.AST) -> tuple[int, int]:
    return getattr(node, "lineno", 1), getattr(node, "end_lineno", getattr(node, "lineno", 1))


def analyze_quality(root: Path) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    file_metrics: list[dict[str, Any]] = []
    duplicate_blocks: dict[str, list[tuple[str, int]]] = defaultdict(list)

    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        try:
            tree = ast.parse(text)
        except SyntaxError as exc:
            findings.append({
                "id": f"syntax:{relative}:{exc.lineno or 1}",
                "title": "Python syntax error",
                "category": "correctness",
                "severity": "critical",
                "confidence": "confirmed",
                "file": relative,
                "line": exc.lineno or 1,
                "end_line": exc.lineno or 1,
                "evidence": exc.msg,
                "why_it_matters": "The file cannot be parsed reliably and may fail at runtime.",
                "suggestion": "Correct the syntax error before relying on analysis for this file.",
            })
            continue

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                start, end = _line_range(node)
                length = end - start + 1
                complexity = _complexity(node)
                if length > 60:
                    findings.append({
                        "id": f"long-function:{relative}:{start}",
                        "title": "Function is unusually long",
                        "category": "maintainability",
                        "severity": "medium",
                        "confidence": "confirmed",
                        "file": relative,
                        "line": start,
                        "end_line": end,
                        "evidence": f"{length} lines",
                        "why_it_matters": "Large functions are harder to test, understand, and safely modify.",
                        "suggestion": "Extract cohesive steps into named functions with explicit responsibilities.",
                    })
                if complexity > 10:
                    findings.append({
                        "id": f"complexity:{relative}:{start}",
                        "title": "High cyclomatic complexity",
                        "category": "complexity",
                        "severity": "high" if complexity > 15 else "medium",
                        "confidence": "confirmed",
                        "file": relative,
                        "line": start,
                        "end_line": end,
                        "evidence": f"Estimated complexity {complexity}",
                        "why_it_matters": "The function has many independent branches and requires extensive test coverage.",
                        "suggestion": "Separate independent decisions and simplify nested control flow.",
                    })
                if not ast.get_docstring(node) and length > 12:
                    findings.append({
                        "id": f"documentation:{relative}:{start}",
                        "title": "Non-trivial function lacks documentation",
                        "category": "maintainability",
                        "severity": "low",
                        "confidence": "confirmed",
                        "file": relative,
                        "line": start,
                        "end_line": end,
                        "evidence": f"{node.name} is {length} lines and has no docstring",
                        "why_it_matters": "The function's contract and important edge cases are not self-described.",
                        "suggestion": "Document inputs, outputs, errors, and non-obvious behavior.",
                    })

            if isinstance(node, ast.ClassDef):
                methods = [child for child in node.body if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))]
                if len(methods) > 20:
                    findings.append({
                        "id": f"god-class:{relative}:{node.lineno}",
                        "title": "Class has a large method surface",
                        "category": "architecture",
                        "severity": "medium",
                        "confidence": "confirmed",
                        "file": relative,
                        "line": node.lineno,
                        "end_line": node.end_lineno or node.lineno,
                        "evidence": f"{len(methods)} methods",
                        "why_it_matters": "A broad class can concentrate responsibilities and become a change bottleneck.",
                        "suggestion": "Identify cohesive responsibilities and extract focused collaborators.",
                    })

        for index in range(0, max(0, len(lines) - 5)):
            block = "\n".join(line.strip() for line in lines[index:index + 6])
            if len(block) >= 80 and not block.startswith("#"):
                digest = hashlib.sha256(block.encode()).hexdigest()[:16]
                duplicate_blocks[digest].append((relative, index + 1))

        for pattern_name, pattern in SECRET_PATTERNS:
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                findings.append({
                    "id": f"{pattern_name}:{relative}:{line}",
                    "title": "Potential hardcoded credential",
                    "category": "security",
                    "severity": "critical",
                    "confidence": "potential",
                    "file": relative,
                    "line": line,
                    "end_line": line,
                    "evidence": "A credential-like assignment or private-key marker was found.",
                    "why_it_matters": "Credentials in source can be exposed through repositories and artifacts.",
                    "suggestion": "Move the value to a secret manager or environment configuration and rotate it.",
                })

        file_metrics.append({
            "file": relative,
            "lines": len(lines),
            "functions": sum(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) for node in ast.walk(tree)),
            "classes": sum(isinstance(node, ast.ClassDef) for node in ast.walk(tree)),
        })

    duplicates = [
        {
            "id": f"duplicate:{digest}",
            "title": "Repeated code block",
            "category": "duplication",
            "severity": "low",
            "confidence": "confirmed",
            "file": locations[0][0],
            "line": locations[0][1],
            "end_line": locations[0][1] + 5,
            "evidence": f"Identical six-line block appears in {len(locations)} locations",
            "why_it_matters": "Duplicated logic may diverge and create inconsistent behavior.",
            "suggestion": "Confirm semantic equivalence before extracting shared logic.",
            "locations": [{"file": file, "line": line} for file, line in locations],
        }
        for digest, locations in duplicate_blocks.items()
        if len(locations) > 1
    ]
    findings.extend(duplicates[:30])
    severity_counts = defaultdict(int)
    for finding in findings:
        severity_counts[finding["severity"]] += 1

    return {
        "findings": findings,
        "files": file_metrics,
        "summary": {
            "total": len(findings),
            "critical": severity_counts["critical"],
            "high": severity_counts["high"],
            "medium": severity_counts["medium"],
            "low": severity_counts["low"],
            "methodology": "Deterministic AST metrics, six-line duplicate fingerprints, and conservative credential patterns.",
        },
    }
