from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Symbol:
    id: str
    name: str
    kind: str
    file: str
    line: int
    end_line: int
    parent_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Relationship:
    source: str
    target: str
    kind: str
    confidence: str = "confirmed"
    line: int | None = None


@dataclass
class ParsedProject:
    files: list[dict[str, Any]]
    symbols: list[Symbol]
    relationships: list[Relationship]
    warnings: list[str] = field(default_factory=list)


class LanguageParser(ABC):
    language: str

    @abstractmethod
    def parse_file(self, path: Path, relative_path: str) -> ParsedProject:
        raise NotImplementedError

