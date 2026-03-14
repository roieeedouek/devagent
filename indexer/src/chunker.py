"""
AST-based code chunking using tree-sitter.

Implements the cAST algorithm:
- Parse file → AST
- Walk top-level AST nodes (functions, classes, imports)
- Greedily merge siblings into chunks of 500-1500 non-whitespace chars
- Recurse into large nodes (e.g. a big class → individual methods)
- Enrich each chunk with metadata before embedding

Usage:
    python indexer/src/chunker.py --repo /path/to/repo [--output chunks.jsonl]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import tree_sitter_python as tspython
import tree_sitter_typescript as tstypescript
import tree_sitter_javascript as tsjavascript
import tree_sitter_java as tsjava
import tree_sitter_go as tsgo
import tree_sitter_rust as tsrust
from tree_sitter import Language, Node, Parser

from config import config

# ---------------------------------------------------------------------------
# Language registry
# ---------------------------------------------------------------------------

LANGUAGE_MAP: dict[str, tuple[Any, list[str]]] = {
    "python": (tspython.language(), [".py"]),
    "typescript": (tstypescript.language_typescript(), [".ts"]),
    "tsx": (tstypescript.language_tsx(), [".tsx"]),
    "javascript": (tsjavascript.language(), [".js", ".mjs", ".cjs"]),
    "java": (tsjava.language(), [".java"]),
    "go": (tsgo.language(), [".go"]),
    "rust": (tsrust.language(), [".rs"]),
}

EXT_TO_LANG: dict[str, str] = {
    ext: lang for lang, (_, exts) in LANGUAGE_MAP.items() for ext in exts
}

# Node types that represent top-level semantic units per language
TOP_LEVEL_TYPES: dict[str, set[str]] = {
    "python": {
        "function_definition", "async_function_definition",
        "class_definition", "decorated_definition",
        "import_statement", "import_from_statement",
        "expression_statement",
    },
    "typescript": {
        "function_declaration", "arrow_function",
        "class_declaration", "interface_declaration",
        "type_alias_declaration", "enum_declaration",
        "import_statement", "export_statement",
        "lexical_declaration", "variable_declaration",
    },
    "tsx": {
        "function_declaration", "arrow_function",
        "class_declaration", "interface_declaration",
        "type_alias_declaration",
        "import_statement", "export_statement",
        "lexical_declaration", "variable_declaration",
    },
    "javascript": {
        "function_declaration", "arrow_function",
        "class_declaration",
        "import_statement", "export_statement",
        "lexical_declaration", "variable_declaration",
    },
    "java": {
        "class_declaration", "interface_declaration",
        "method_declaration", "constructor_declaration",
        "import_declaration",
    },
    "go": {
        "function_declaration", "method_declaration",
        "type_declaration", "import_declaration",
        "var_declaration", "const_declaration",
    },
    "rust": {
        "function_item", "struct_item", "enum_item",
        "impl_item", "trait_item", "mod_item",
        "use_declaration",
    },
}

METHOD_TYPES: dict[str, set[str]] = {
    "python": {"function_definition", "async_function_definition", "decorated_definition"},
    "typescript": {"method_definition", "function_declaration", "arrow_function"},
    "tsx": {"method_definition", "function_declaration", "arrow_function"},
    "javascript": {"method_definition", "function_declaration", "arrow_function"},
    "java": {"method_declaration", "constructor_declaration"},
    "go": {"method_declaration"},
    "rust": {"function_item"},
}

CLASS_TYPES: dict[str, set[str]] = {
    "python": {"class_definition"},
    "typescript": {"class_declaration", "interface_declaration"},
    "tsx": {"class_declaration"},
    "javascript": {"class_declaration"},
    "java": {"class_declaration", "interface_declaration"},
    "go": {"type_declaration"},
    "rust": {"struct_item", "impl_item", "trait_item"},
}


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class Chunk:
    file_path: str
    language: str
    chunk_type: str           # function | class | method | module_header | imports | block
    content: str
    line_range: list[int]     # [start_line, end_line]
    parent_scope: str | None = None
    imports: list[str] = field(default_factory=list)
    signature: str | None = None
    docstring: str | None = None
    calls: list[str] = field(default_factory=list)

    def non_whitespace_len(self) -> int:
        return len(re.sub(r"\s+", "", self.content))

    def to_dict(self) -> dict:
        return asdict(self)

    def to_embed_text(self) -> str:
        """Format chunk for embedding (matches Voyage Code 3 recommendations)."""
        lines = [f"```{self.language}", f"# File: {self.file_path}"]
        if self.signature:
            lines.append(f"# Signature: {self.signature}")
        if self.parent_scope:
            lines.append(f"# In: {self.parent_scope}")
        lines.append(self.content)
        lines.append("```")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Parser helpers
# ---------------------------------------------------------------------------

def get_parser(language: str) -> Parser:
    lang_obj, _ = LANGUAGE_MAP[language]
    parser = Parser(Language(lang_obj))
    return parser


def non_ws_len(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def node_text(node: Node, source: bytes) -> str:
    return source[node.start_byte:node.end_byte].decode("utf-8", errors="replace")


def extract_docstring(node: Node, source: bytes, language: str) -> str | None:
    """Extract docstring from the first child of a function/class node."""
    for child in node.children:
        if child.type in ("block", "statement_block", "declaration_list"):
            for grandchild in child.children:
                if grandchild.type in ("expression_statement", "string"):
                    text = node_text(grandchild, source).strip()
                    if text.startswith(('"""', "'''", '"', "'")):
                        # Remove quotes
                        return text.strip("\"'")
            break
    return None


def extract_calls(node: Node, source: bytes) -> list[str]:
    """Walk node subtree and collect all call identifiers."""
    calls: list[str] = []
    queue = [node]
    while queue:
        n = queue.pop()
        if n.type == "call":
            func_node = n.child_by_field_name("function") or n.children[0]
            calls.append(node_text(func_node, source).split("(")[0].strip())
        queue.extend(n.children)
    return list(dict.fromkeys(calls))  # deduplicate preserving order


def extract_signature(node: Node, source: bytes, language: str) -> str | None:
    """Extract function/method signature (up to the body)."""
    text = node_text(node, source)
    # Take everything before the body/block
    for sep in [" {", ":\n", " ->"]:
        idx = text.find(sep)
        if idx != -1:
            return text[:idx].strip()
    # Fallback: first line
    return text.split("\n")[0].strip()


def extract_imports(root: Node, source: bytes, language: str) -> list[str]:
    """Extract all import statements from a file's root node."""
    imports = []
    import_types = {
        "python": {"import_statement", "import_from_statement"},
        "typescript": {"import_statement"},
        "tsx": {"import_statement"},
        "javascript": {"import_statement"},
        "java": {"import_declaration"},
        "go": {"import_declaration"},
        "rust": {"use_declaration"},
    }.get(language, set())

    for child in root.children:
        if child.type in import_types:
            imports.append(node_text(child, source).strip())
    return imports


def get_node_name(node: Node, source: bytes) -> str | None:
    """Get the declared name of a function/class/method node."""
    name_node = node.child_by_field_name("name")
    if name_node:
        return node_text(name_node, source)
    return None


# ---------------------------------------------------------------------------
# Core chunking logic
# ---------------------------------------------------------------------------

def chunk_file(file_path: str, repo_root: str) -> list[Chunk]:
    """
    Parse and chunk a single file. Returns a list of Chunk objects.
    Falls back to sliding window for unsupported or binary files.
    """
    path = Path(file_path)
    rel_path = str(path.relative_to(repo_root)) if repo_root else file_path

    # Detect language
    language = EXT_TO_LANG.get(path.suffix.lower())
    if language is None:
        return _sliding_window_chunks(file_path, rel_path, language="text")

    try:
        source_bytes = path.read_bytes()
        source = source_bytes.decode("utf-8", errors="replace")
    except (OSError, UnicodeDecodeError):
        return []

    try:
        parser = get_parser(language)
        tree = parser.parse(source_bytes)
    except Exception:
        return _sliding_window_chunks(file_path, rel_path, language=language, source=source)

    root = tree.root_node
    file_imports = extract_imports(root, source_bytes, language)
    top_types = TOP_LEVEL_TYPES.get(language, set())

    chunks: list[Chunk] = []
    _chunk_node_list(
        nodes=root.children,
        source_bytes=source_bytes,
        language=language,
        rel_path=rel_path,
        file_imports=file_imports,
        top_types=top_types,
        parent_scope=None,
        chunks=chunks,
    )

    return chunks


def _chunk_node_list(
    nodes: list[Node],
    source_bytes: bytes,
    language: str,
    rel_path: str,
    file_imports: list[str],
    top_types: set[str],
    parent_scope: str | None,
    chunks: list[Chunk],
) -> None:
    """
    Greedy merging of sibling nodes into chunks within [min, max] non-ws char bounds.
    Recurse into large class bodies.
    """
    pending: list[Node] = []
    pending_text = ""

    def flush_pending() -> None:
        nonlocal pending, pending_text
        if not pending:
            return
        combined = "\n".join(node_text(n, source_bytes) for n in pending)
        chunk_type = _classify_nodes(pending, language)
        chunk = Chunk(
            file_path=rel_path,
            language=language,
            chunk_type=chunk_type,
            content=combined,
            line_range=[pending[0].start_point[0] + 1, pending[-1].end_point[0] + 1],
            parent_scope=parent_scope,
            imports=file_imports if chunk_type != "imports" else [],
            calls=_collect_calls(pending, source_bytes),
        )
        chunks.append(chunk)
        pending = []
        pending_text = ""

    for node in nodes:
        if node.type in ("comment", "line_comment", "block_comment"):
            continue

        node_src = node_text(node, source_bytes)
        node_nws = non_ws_len(node_src)

        # Large class/struct: recurse into its methods
        if node.type in CLASS_TYPES.get(language, set()) and node_nws > config.chunk_max_chars:
            flush_pending()
            class_name = get_node_name(node, source_bytes)
            # Emit a class header chunk (signature + docstring only)
            header_text = _extract_class_header(node, source_bytes, language)
            chunks.append(Chunk(
                file_path=rel_path,
                language=language,
                chunk_type="class",
                content=header_text,
                line_range=[node.start_point[0] + 1, node.end_point[0] + 1],
                parent_scope=parent_scope,
                imports=file_imports,
                signature=extract_signature(node, source_bytes, language),
                docstring=extract_docstring(node, source_bytes, language),
                calls=[],
            ))
            # Recurse into body children
            body = _get_body(node, language)
            if body:
                method_types = METHOD_TYPES.get(language, set())
                method_nodes = [c for c in body.children if c.type in method_types]
                if method_nodes:
                    _chunk_node_list(
                        nodes=method_nodes,
                        source_bytes=source_bytes,
                        language=language,
                        rel_path=rel_path,
                        file_imports=file_imports,
                        top_types=method_types,
                        parent_scope=class_name,
                        chunks=chunks,
                    )
            continue

        # Single node larger than max: emit as-is (can't split further)
        if node_nws > config.chunk_max_chars and not pending:
            chunk = Chunk(
                file_path=rel_path,
                language=language,
                chunk_type=_classify_single(node, language),
                content=node_src,
                line_range=[node.start_point[0] + 1, node.end_point[0] + 1],
                parent_scope=parent_scope,
                imports=file_imports,
                signature=extract_signature(node, source_bytes, language),
                docstring=extract_docstring(node, source_bytes, language),
                calls=extract_calls(node, source_bytes),
            )
            chunks.append(chunk)
            continue

        # Greedy merge
        if non_ws_len(pending_text + node_src) > config.chunk_max_chars and pending:
            flush_pending()

        pending.append(node)
        pending_text += node_src

        if non_ws_len(pending_text) >= config.chunk_min_chars:
            flush_pending()

    flush_pending()


def _collect_calls(nodes: list[Node], source_bytes: bytes) -> list[str]:
    calls = []
    for n in nodes:
        calls.extend(extract_calls(n, source_bytes))
    return list(dict.fromkeys(calls))


def _classify_nodes(nodes: list[Node], language: str) -> str:
    types = {n.type for n in nodes}
    if types & METHOD_TYPES.get(language, set()):
        return "method" if any(n.type in METHOD_TYPES.get(language, set()) for n in nodes) else "function"
    if types & CLASS_TYPES.get(language, set()):
        return "class"
    import_types_map = {
        "python": {"import_statement", "import_from_statement"},
        "typescript": {"import_statement"}, "tsx": {"import_statement"},
        "javascript": {"import_statement"}, "java": {"import_declaration"},
        "go": {"import_declaration"}, "rust": {"use_declaration"},
    }
    if types & import_types_map.get(language, set()):
        return "imports"
    return "block"


def _classify_single(node: Node, language: str) -> str:
    if node.type in METHOD_TYPES.get(language, set()):
        return "method"
    if node.type in CLASS_TYPES.get(language, set()):
        return "class"
    func_types = {
        "python": {"function_definition", "async_function_definition"},
        "typescript": {"function_declaration"}, "tsx": {"function_declaration"},
        "javascript": {"function_declaration"}, "java": {"method_declaration"},
        "go": {"function_declaration"}, "rust": {"function_item"},
    }
    if node.type in func_types.get(language, set()):
        return "function"
    return "block"


def _get_body(node: Node, language: str) -> Node | None:
    body_field_names = ["body", "block", "declaration_list"]
    for field_name in body_field_names:
        body = node.child_by_field_name(field_name)
        if body:
            return body
    for child in node.children:
        if child.type in ("block", "class_body", "declaration_list", "field_declaration_list"):
            return child
    return None


def _extract_class_header(node: Node, source_bytes: bytes, language: str) -> str:
    """Return the class signature line(s) without the full body."""
    full_text = node_text(node, source_bytes)
    body = _get_body(node, language)
    if body:
        body_text = node_text(body, source_bytes)
        idx = full_text.find(body_text)
        if idx != -1:
            return full_text[:idx].rstrip() + " { ... }"
    # Fallback: first two lines
    lines = full_text.split("\n")
    return "\n".join(lines[:2]) + " ..."


def _sliding_window_chunks(
    file_path: str, rel_path: str, language: str, source: str = ""
) -> list[Chunk]:
    """Fallback for files without AST support: sliding window with 50% overlap."""
    if not source:
        try:
            source = Path(file_path).read_text(errors="replace")
        except OSError:
            return []

    window = config.chunk_max_chars
    step = window // 2
    chunks = []
    lines = source.splitlines(keepends=True)
    text = source
    i = 0
    chunk_idx = 0
    while i < len(text):
        chunk_text = text[i : i + window]
        start_line = text[:i].count("\n") + 1
        end_line = start_line + chunk_text.count("\n")
        chunks.append(Chunk(
            file_path=rel_path,
            language=language or "text",
            chunk_type="block",
            content=chunk_text,
            line_range=[start_line, end_line],
        ))
        i += step
        chunk_idx += 1
        if i >= len(text) and chunk_idx > 0:
            break
    return chunks


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def chunk_repo(repo_root: str) -> list[Chunk]:
    """Chunk all supported files in a repository."""
    chunks: list[Chunk] = []
    repo_path = Path(repo_root)
    skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".mypy_cache"}

    for path in repo_path.rglob("*"):
        if path.is_file() and not any(part in skip_dirs for part in path.parts):
            if path.suffix.lower() in EXT_TO_LANG:
                file_chunks = chunk_file(str(path), repo_root)
                chunks.extend(file_chunks)

    return chunks


def main() -> None:
    parser = argparse.ArgumentParser(description="Chunk a repository's source files")
    parser.add_argument("--repo", required=True, help="Path to repository root")
    parser.add_argument("--output", default="-", help="Output JSONL file (default: stdout)")
    args = parser.parse_args()

    chunks = chunk_repo(args.repo)
    out = sys.stdout if args.output == "-" else open(args.output, "w")
    try:
        for chunk in chunks:
            out.write(json.dumps(chunk.to_dict()) + "\n")
    finally:
        if args.output != "-":
            out.close()

    print(f"Chunked {len(chunks)} chunks from {args.repo}", file=sys.stderr)


if __name__ == "__main__":
    main()
