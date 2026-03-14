"""
Neo4j code knowledge graph builder.

Parses a repository with tree-sitter and constructs a structural graph:
- Nodes: Module, Class, Function, Method, Interface, Variable
- Edges: CONTAINS, CALLS, IMPORTS, INHERITS, IMPLEMENTS, OVERRIDES, TESTS, MODIFIES

Usage:
    python graph_builder.py --repo /path/to/repo --repo-name myrepo
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from neo4j import GraphDatabase, Session
from tree_sitter import Node

from chunker import (
    CLASS_TYPES,
    EXT_TO_LANG,
    METHOD_TYPES,
    TOP_LEVEL_TYPES,
    extract_calls,
    extract_docstring,
    extract_signature,
    get_node_name,
    get_parser,
    node_text,
)
from config import config


# ---------------------------------------------------------------------------
# Data model for graph nodes/edges
# ---------------------------------------------------------------------------

@dataclass
class GraphNode:
    type: str          # Module | Class | Function | Method | Interface | Variable
    name: str
    file_path: str
    line_range: list[int]
    language: str = ""
    docstring: str | None = None
    signature: str | None = None
    class_name: str | None = None   # for Method nodes


@dataclass
class GraphEdge:
    type: str          # CONTAINS | CALLS | IMPORTS | INHERITS | IMPLEMENTS | OVERRIDES | TESTS | MODIFIES
    from_name: str
    from_file: str
    to_name: str
    to_file: str | None = None      # None = unresolved cross-file ref


# ---------------------------------------------------------------------------
# AST extraction per file
# ---------------------------------------------------------------------------

def extract_graph_data(
    file_path: str, repo_root: str
) -> tuple[list[GraphNode], list[GraphEdge]]:
    """Parse a single file and return nodes + edges."""
    path = Path(file_path)
    rel_path = str(path.relative_to(repo_root))
    language = EXT_TO_LANG.get(path.suffix.lower())
    if language is None:
        return [], []

    try:
        source_bytes = path.read_bytes()
    except OSError:
        return [], []

    try:
        parser = get_parser(language)
        tree = parser.parse(source_bytes)
    except Exception:
        return [], []

    root = tree.root_node
    nodes: list[GraphNode] = []
    edges: list[GraphEdge] = []

    # Module node
    module_node = GraphNode(
        type="Module",
        name=rel_path,
        file_path=rel_path,
        line_range=[1, root.end_point[0] + 1],
        language=language,
    )
    nodes.append(module_node)

    # Extract imports → IMPORTS edges (unresolved; resolved later)
    import_refs = _extract_import_refs(root, source_bytes, language)
    for ref in import_refs:
        edges.append(GraphEdge(
            type="IMPORTS",
            from_name=rel_path,
            from_file=rel_path,
            to_name=ref,
            to_file=None,
        ))

    # Walk top-level children
    _walk_top_level(root.children, source_bytes, language, rel_path, nodes, edges)

    return nodes, edges


def _walk_top_level(
    children: list[Node],
    source_bytes: bytes,
    language: str,
    file_path: str,
    nodes: list[GraphNode],
    edges: list[GraphEdge],
    parent_class: str | None = None,
) -> None:
    """Recursively extract definitions and call edges from top-level nodes."""
    class_types = CLASS_TYPES.get(language, set())
    method_types = METHOD_TYPES.get(language, set())

    for node in children:
        node_type = node.type

        if node_type in class_types:
            class_name = get_node_name(node, source_bytes) or "UnknownClass"
            class_node = GraphNode(
                type=_map_class_type(node_type, language),
                name=class_name,
                file_path=file_path,
                line_range=[node.start_point[0] + 1, node.end_point[0] + 1],
                language=language,
                signature=extract_signature(node, source_bytes, language),
                docstring=extract_docstring(node, source_bytes, language),
            )
            nodes.append(class_node)
            edges.append(GraphEdge(
                type="CONTAINS",
                from_name=parent_class or file_path,
                from_file=file_path,
                to_name=class_name,
                to_file=file_path,
            ))

            # Inheritance
            for base in _extract_bases(node, source_bytes, language):
                edges.append(GraphEdge(
                    type="INHERITS",
                    from_name=class_name,
                    from_file=file_path,
                    to_name=base,
                    to_file=None,
                ))

            # Recurse into body
            body = _get_body_node(node)
            if body:
                _walk_top_level(body.children, source_bytes, language, file_path, nodes, edges, parent_class=class_name)

        elif node_type in method_types or _is_function(node_type, language):
            func_name = get_node_name(node, source_bytes) or "anonymous"
            is_method = parent_class is not None
            func_node = GraphNode(
                type="Method" if is_method else "Function",
                name=func_name,
                file_path=file_path,
                line_range=[node.start_point[0] + 1, node.end_point[0] + 1],
                language=language,
                signature=extract_signature(node, source_bytes, language),
                docstring=extract_docstring(node, source_bytes, language),
                class_name=parent_class,
            )
            nodes.append(func_node)

            container = parent_class or file_path
            edges.append(GraphEdge(
                type="CONTAINS",
                from_name=container,
                from_file=file_path,
                to_name=func_name,
                to_file=file_path,
            ))

            # Call edges
            for callee in extract_calls(node, source_bytes):
                if callee != func_name:  # skip self-recursion for now
                    edges.append(GraphEdge(
                        type="CALLS",
                        from_name=func_name,
                        from_file=file_path,
                        to_name=callee,
                        to_file=None,
                    ))

            # TESTS inference: test_ prefix → infer tested function name
            if func_name.startswith("test_"):
                tested = func_name[5:]  # strip "test_"
                edges.append(GraphEdge(
                    type="TESTS",
                    from_name=func_name,
                    from_file=file_path,
                    to_name=tested,
                    to_file=None,
                ))


def _is_function(node_type: str, language: str) -> bool:
    func_types = {
        "python": {"function_definition", "async_function_definition"},
        "typescript": {"function_declaration"},
        "tsx": {"function_declaration"},
        "javascript": {"function_declaration"},
        "java": {"method_declaration", "constructor_declaration"},
        "go": {"function_declaration"},
        "rust": {"function_item"},
    }
    return node_type in func_types.get(language, set())


def _map_class_type(node_type: str, language: str) -> str:
    interface_types = {
        "typescript": {"interface_declaration"},
        "tsx": {"interface_declaration"},
        "java": {"interface_declaration"},
    }
    if node_type in interface_types.get(language, set()):
        return "Interface"
    return "Class"


def _get_body_node(node: Node) -> Node | None:
    for field_name in ("body", "block", "declaration_list"):
        body = node.child_by_field_name(field_name)
        if body:
            return body
    for child in node.children:
        if child.type in ("block", "class_body", "declaration_list"):
            return child
    return None


def _extract_bases(node: Node, source_bytes: bytes, language: str) -> list[str]:
    """Extract base class names from a class definition."""
    bases = []
    # Python: argument_list after class name
    # Java: superclass field
    # TypeScript: heritage_clause
    for child in node.children:
        if child.type in ("argument_list", "bases"):
            for arg in child.children:
                if arg.type in ("identifier", "attribute"):
                    bases.append(node_text(arg, source_bytes))
        elif child.type == "superclass":
            bases.append(node_text(child, source_bytes).lstrip("extends ").strip())
        elif child.type == "class_heritage":
            text = node_text(child, source_bytes)
            for m in re.finditer(r"\b(\w+)\b", text.replace("extends", "").replace("implements", "")):
                bases.append(m.group(1))
    return bases


def _extract_import_refs(root: Node, source_bytes: bytes, language: str) -> list[str]:
    """Return module names referenced in import statements."""
    refs = []
    import_type_map = {
        "python": {"import_statement", "import_from_statement"},
        "typescript": {"import_statement"},
        "tsx": {"import_statement"},
        "javascript": {"import_statement"},
        "java": {"import_declaration"},
        "go": {"import_declaration"},
        "rust": {"use_declaration"},
    }
    import_types = import_type_map.get(language, set())
    for child in root.children:
        if child.type in import_types:
            text = node_text(child, source_bytes).strip()
            # Extract the module path (heuristic: string literals or dotted names)
            for m in re.finditer(r'["\']([^"\']+)["\']', text):
                refs.append(m.group(1))
    return refs


# ---------------------------------------------------------------------------
# Neo4j ingestion
# ---------------------------------------------------------------------------

def get_neo4j_session() -> Session:
    driver = GraphDatabase.driver(
        config.neo4j_url,
        auth=(config.neo4j_user, config.neo4j_password),
    )
    return driver.session()


def clear_file_data(session: Session, file_path: str) -> None:
    """Delete all nodes belonging to a file (for incremental re-indexing)."""
    session.run(
        "MATCH (n {file_path: $file_path}) DETACH DELETE n",
        file_path=file_path,
    )


def ensure_indexes(session: Session) -> None:
    """Create Neo4j indexes for fast lookups."""
    for label, prop in [
        ("Module", "name"), ("Module", "file_path"),
        ("Class", "name"), ("Class", "file_path"),
        ("Function", "name"), ("Function", "file_path"),
        ("Method", "name"), ("Method", "file_path"),
        ("Interface", "name"),
    ]:
        session.run(
            f"CREATE INDEX {label.lower()}_{prop}_idx IF NOT EXISTS "
            f"FOR (n:{label}) ON (n.{prop})"
        )


def ingest_nodes(session: Session, nodes: list[GraphNode]) -> None:
    """Bulk-insert nodes using UNWIND."""
    if not nodes:
        return
    data = [
        {
            "type": n.type,
            "name": n.name,
            "file_path": n.file_path,
            "line_start": n.line_range[0],
            "line_end": n.line_range[1],
            "language": n.language,
            "docstring": n.docstring,
            "signature": n.signature,
            "class_name": n.class_name,
        }
        for n in nodes
    ]
    session.run(
        """
        UNWIND $nodes AS props
        CALL apoc.merge.node([props.type], {name: props.name, file_path: props.file_path}, props)
        YIELD node
        RETURN count(node)
        """,
        nodes=data,
    )


def ingest_edges(session: Session, edges: list[GraphEdge]) -> None:
    """Bulk-insert edges using UNWIND. Skips unresolvable cross-file refs."""
    if not edges:
        return

    # Group by type for efficient queries
    by_type: dict[str, list[GraphEdge]] = {}
    for e in edges:
        by_type.setdefault(e.type, []).append(e)

    for edge_type, edge_list in by_type.items():
        data = [
            {
                "from_name": e.from_name,
                "from_file": e.from_file,
                "to_name": e.to_name,
                "to_file": e.to_file,
            }
            for e in edge_list
        ]
        session.run(
            f"""
            UNWIND $edges AS e
            MATCH (from {{name: e.from_name, file_path: e.from_file}})
            MATCH (to {{name: e.to_name}})
            MERGE (from)-[:{edge_type}]->(to)
            """,
            edges=data,
        )


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def build_graph(repo_root: str) -> None:
    """Build the full code knowledge graph for a repository."""
    repo_path = Path(repo_root)
    skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}

    all_nodes: list[GraphNode] = []
    all_edges: list[GraphEdge] = []

    files = [
        p for p in repo_path.rglob("*")
        if p.is_file()
        and p.suffix.lower() in EXT_TO_LANG
        and not any(part in skip_dirs for part in p.parts)
    ]

    print(f"Parsing {len(files)} files for graph construction...", file=sys.stderr)
    for path in files:
        nodes, edges = extract_graph_data(str(path), repo_root)
        all_nodes.extend(nodes)
        all_edges.extend(edges)

    print(
        f"Extracted {len(all_nodes)} nodes, {len(all_edges)} edges. Ingesting into Neo4j...",
        file=sys.stderr,
    )

    with get_neo4j_session() as session:
        ensure_indexes(session)
        ingest_nodes(session, all_nodes)
        ingest_edges(session, all_edges)

    print("Graph construction complete.", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Neo4j code knowledge graph")
    parser.add_argument("--repo", required=True, help="Path to repository root")
    args = parser.parse_args()

    build_graph(args.repo)


if __name__ == "__main__":
    main()
