from __future__ import annotations

from pathlib import Path

from tree_sitter import Language, Parser
import tree_sitter_javascript
import tree_sitter_typescript

from backend.app.analysis.base import LanguageParser, ParsedProject, Relationship, Symbol


class JavaScriptParser(LanguageParser):
    language = "JavaScript"

    def __init__(self) -> None:
        self.javascript_parser = Parser(Language(tree_sitter_javascript.language()))
        self.typescript_parser = Parser(Language(tree_sitter_typescript.language_typescript()))
        self.tsx_parser = Parser(Language(tree_sitter_typescript.language_tsx()))

    def parse_file(self, path: Path, relative_path: str) -> ParsedProject:
        source = path.read_bytes()
        extension = Path(relative_path).suffix
        parser = (
            self.tsx_parser
            if extension == ".tsx"
            else self.typescript_parser
            if extension == ".ts"
            else self.javascript_parser
        )
        tree = parser.parse(source)
        warnings = []
        if tree.root_node.has_error:
            warnings.append(f"{relative_path}: syntax errors detected; partial analysis used")

        file_id = f"file:{relative_path}"
        language = "TypeScript" if extension in {".ts", ".tsx"} else "JavaScript"
        module_name = relative_path.replace("\\", "/").removesuffix(extension).replace("/", ".")
        symbols: list[Symbol] = []
        relationships: list[Relationship] = []

        def text(node) -> str:
            return source[node.start_byte:node.end_byte].decode("utf-8", errors="replace")

        def walk(node, parent_id: str | None = None) -> None:
            if node.type in {"function_declaration", "generator_function_declaration"}:
                name_node = node.child_by_field_name("name")
                name = text(name_node) if name_node else "anonymous"
                symbol_id = f"function:{relative_path}:{name}:{node.start_point.row + 1}"
                symbols.append(Symbol(symbol_id, name, "function", relative_path, node.start_point.row + 1, node.end_point.row + 1, parent_id))
                if parent_id:
                    relationships.append(Relationship(parent_id, symbol_id, "contains"))
                parent_id = symbol_id
            elif node.type == "class_declaration":
                name_node = node.child_by_field_name("name")
                name = text(name_node) if name_node else "anonymous"
                symbol_id = f"class:{relative_path}:{name}:{node.start_point.row + 1}"
                symbols.append(Symbol(symbol_id, name, "class", relative_path, node.start_point.row + 1, node.end_point.row + 1, parent_id))
                if parent_id:
                    relationships.append(Relationship(parent_id, symbol_id, "contains"))
                parent_id = symbol_id
            elif node.type == "import_statement":
                source_node = node.child_by_field_name("source")
                if source_node:
                    relationships.append(Relationship(file_id, text(source_node).strip("'\""), "imports", line=node.start_point.row + 1))
                return
            elif node.type == "call_expression":
                function_node = node.child_by_field_name("function")
                if function_node and parent_id:
                    relationships.append(Relationship(parent_id, text(function_node), "calls", line=node.start_point.row + 1))
            for child in node.named_children:
                walk(child, parent_id)

        walk(tree.root_node)
        module = Symbol(f"module:{relative_path}", module_name, "module", relative_path, 1, max(1, len(source.splitlines())), metadata={"language": language})
        symbols.insert(0, module)
        relationships.insert(0, Relationship(file_id, module.id, "contains"))
        return ParsedProject(
            files=[{"id": file_id, "path": relative_path, "language": language, "line_count": len(source.splitlines()), "size_bytes": len(source)}],
            symbols=symbols,
            relationships=relationships,
            warnings=warnings,
        )
