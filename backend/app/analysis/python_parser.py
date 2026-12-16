from __future__ import annotations

from pathlib import Path

from tree_sitter import Language, Parser
import tree_sitter_python

from backend.app.analysis.base import LanguageParser, ParsedProject, Relationship, Symbol


class PythonParser(LanguageParser):
    language = "Python"

    def __init__(self) -> None:
        self.parser = Parser(Language(tree_sitter_python.language()))

    def _text(self, node, source: bytes) -> str:
        return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")

    def _child(self, node, type_name: str):
        return next((child for child in node.children if child.type == type_name), None)

    def parse_file(self, path: Path, relative_path: str) -> ParsedProject:
        source = path.read_bytes()
        tree = self.parser.parse(source)
        warnings = []
        if tree.root_node.has_error:
            warnings.append(f"{relative_path}: syntax errors detected; partial analysis used")

        symbols: list[Symbol] = []
        relationships: list[Relationship] = []
        file_id = f"file:{relative_path}"
        module_name = relative_path.replace("\\", "/").removesuffix(".py").replace("/", ".")
        if module_name.endswith(".__init__"):
            module_name = module_name.removesuffix(".__init__")

        def add_symbol(
            node,
            kind: str,
            parent_id: str | None,
            name: str | None = None,
            metadata: dict | None = None,
        ) -> Symbol:
            name_node = self._child(node, "identifier")
            symbol_name = name or (self._text(name_node, source) if name_node else "anonymous")
            symbol_id = f"{kind}:{relative_path}:{symbol_name}:{node.start_point.row + 1}"
            symbol = Symbol(
                id=symbol_id,
                name=symbol_name,
                kind=kind,
                file=relative_path,
                line=node.start_point.row + 1,
                end_line=node.end_point.row + 1,
                parent_id=parent_id,
                metadata=metadata or {},
            )
            symbols.append(symbol)
            if parent_id:
                relationships.append(Relationship(parent_id, symbol_id, "contains"))
            return symbol

        class_stack: list[Symbol] = []
        function_stack: list[Symbol] = []

        def walk(node, parent_id: str | None = None) -> None:
            if node.type == "class_definition":
                symbol = add_symbol(node, "class", parent_id)
                class_stack.append(symbol)
                superclasses = self._child(node, "argument_list")
                if superclasses:
                    for child in superclasses.named_children:
                        if child.type in {"identifier", "attribute"}:
                            relationships.append(
                                Relationship(
                                    symbol.id,
                                    self._text(child, source),
                                    "inherits",
                                    line=child.start_point.row + 1,
                                )
                            )
                for child in node.named_children:
                    walk(child, symbol.id)
                class_stack.pop()
                return

            if node.type == "function_definition":
                symbol = add_symbol(
                    node,
                    "method" if class_stack else "function",
                    parent_id,
                    metadata={"async": node.child_by_field_name("async") is not None},
                )
                function_stack.append(symbol)
                for child in node.named_children:
                    walk(child, symbol.id)
                function_stack.pop()
                return

            if node.type == "import_statement":
                for alias in node.named_children:
                    imported = self._text(alias, source).split(" as ")[0].strip()
                    relationships.append(
                        Relationship(
                            file_id,
                            imported,
                            "imports",
                            line=node.start_point.row + 1,
                        )
                    )
                return

            if node.type == "import_from_statement":
                module_node = node.child_by_field_name("module_name")
                module = self._text(module_node, source) if module_node else ""
                for alias in node.children_by_field_name("name"):
                    imported_name = self._text(alias, source).split(" as ")[0].strip()
                    target = f"{module}.{imported_name}" if module else imported_name
                    relationships.append(
                        Relationship(
                            file_id,
                            target,
                            "imports",
                            line=node.start_point.row + 1,
                        )
                    )
                return

            if node.type == "call" and function_stack:
                function_node = node.child_by_field_name("function")
                if function_node:
                    relationships.append(
                        Relationship(
                            function_stack[-1].id,
                            self._text(function_node, source),
                            "calls",
                            line=node.start_point.row + 1,
                        )
                    )

            for child in node.named_children:
                walk(child, parent_id)

        walk(tree.root_node)
        module_symbol = Symbol(
            id=f"module:{relative_path}",
            name=module_name,
            kind="module",
            file=relative_path,
            line=1,
            end_line=max(1, len(source.splitlines())),
            metadata={"language": self.language},
        )
        symbols.insert(0, module_symbol)
        relationships.insert(0, Relationship(file_id, module_symbol.id, "contains"))
        return ParsedProject(
            files=[
                {
                    "id": file_id,
                    "path": relative_path,
                    "language": self.language,
                    "line_count": len(source.splitlines()),
                    "size_bytes": len(source),
                }
            ],
            symbols=symbols,
            relationships=relationships,
            warnings=warnings,
        )

