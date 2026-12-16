from __future__ import annotations

from pathlib import Path

from backend.app.analysis.base import LanguageParser, ParsedProject
from backend.app.analysis.python_parser import PythonParser
from backend.app.analysis.javascript_parser import JavaScriptParser


class AnalysisEngine:
    def __init__(self) -> None:
        self.parsers: dict[str, LanguageParser] = {
            ".py": PythonParser(),
            ".js": JavaScriptParser(),
            ".jsx": JavaScriptParser(),
            ".ts": JavaScriptParser(),
            ".tsx": JavaScriptParser(),
        }

    def analyze(self, root: Path) -> ParsedProject:
        combined = ParsedProject(files=[], symbols=[], relationships=[], warnings=[])
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in self.parsers:
                continue
            relative = path.relative_to(root).as_posix()
            parsed = self.parsers[path.suffix.lower()].parse_file(path, relative)
            combined.files.extend(parsed.files)
            combined.symbols.extend(parsed.symbols)
            combined.relationships.extend(parsed.relationships)
            combined.warnings.extend(parsed.warnings)
        return combined

