"""
Aider-style repository map using PageRank.

Generates a lightweight (~1K token) architectural overview of the repository.
Personalized toward a set of "active" files to surface most relevant context.

Algorithm:
1. Extract all definitions and cross-file references via tree-sitter
2. Build a NetworkX directed graph (nodes=files, edges=cross-file references)
3. Run PageRank with personalization biased toward active files (10x weight)
4. Format as a condensed tree: top-ranked files with their key definitions

Usage:
    python repomap.py --repo /path/to/repo [--active-files "a.py,b.py"] [--max-tokens 1000]
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

import networkx as nx

from chunker import (
    CLASS_TYPES,
    EXT_TO_LANG,
    METHOD_TYPES,
    get_node_name,
    get_parser,
    node_text,
)


# ---------------------------------------------------------------------------
# Definition extraction
# ---------------------------------------------------------------------------

@dataclass_like = None  # avoid import at top; use plain dict below

def extract_definitions(file_path: str, repo_root: str) -> tuple[list[dict], list[str]]:
    """
    Return (definitions, referenced_files) for a single file.

    definitions: list of {name, type, signature, line}
    referenced_files: list of relative file paths this file imports/references
    """
    from chunker import (
        extract_signature, get_node_name, _is_function, _extract_import_refs,
        _get_body_node, CLASS_TYPES, METHOD_TYPES
    )
    import re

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
    defs: list[dict] = []
    class_types = CLASS_TYPES.get(language, set())
    method_types = METHOD_TYPES.get(language, set())

    def walk(children, parent_class=None):
        for node in children:
            if node.type in class_types:
                name = get_node_name(node, source_bytes) or "?"
                sig = extract_signature(node, source_bytes, language)
                defs.append({"name": name, "type": "class", "signature": sig, "line": node.start_point[0] + 1, "parent": parent_class})
                body = _get_body_node(node)
                if body:
                    walk(body.children, parent_class=name)
            elif node.type in method_types or _is_function(node.type, language):
                name = get_node_name(node, source_bytes) or "?"
                sig = extract_signature(node, source_bytes, language)
                defs.append({"name": name, "type": "method" if parent_class else "function", "signature": sig, "line": node.start_point[0] + 1, "parent": parent_class})

    walk(root.children)

    # Referenced files from imports
    import_refs = _extract_import_refs(root, source_bytes, language)
    ref_files = _resolve_imports(import_refs, path, repo_root)

    return defs, ref_files


def _resolve_imports(import_strs: list[str], from_file: Path, repo_root: str) -> list[str]:
    """
    Best-effort: resolve import strings to relative file paths.
    Returns only refs that exist as actual files in the repo.
    """
    root = Path(repo_root)
    resolved = []
    for imp in import_strs:
        # Relative import: "./foo" or "../bar"
        if imp.startswith("."):
            candidate = (from_file.parent / imp).resolve()
            for ext in [".py", ".ts", ".tsx", ".js", ".go", ".rs", ".java"]:
                p = candidate.with_suffix(ext)
                if p.exists():
                    try:
                        resolved.append(str(p.relative_to(root)))
                    except ValueError:
                        pass
                    break
        else:
            # Dotted module path (Python): foo.bar → foo/bar.py
            dotted = imp.replace(".", "/")
            for ext in [".py", ".ts", ".js"]:
                p = root / (dotted + ext)
                if p.exists():
                    resolved.append(str(p.relative_to(root)))
                    break
    return resolved


# ---------------------------------------------------------------------------
# Graph construction & PageRank
# ---------------------------------------------------------------------------

def build_reference_graph(repo_root: str) -> tuple[nx.DiGraph, dict[str, list[dict]]]:
    """
    Build a file-level reference graph.
    Returns (graph, file_definitions) where file_definitions maps rel_path → defs list.
    """
    root = Path(repo_root)
    skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}

    files = [
        p for p in root.rglob("*")
        if p.is_file()
        and p.suffix.lower() in EXT_TO_LANG
        and not any(part in skip_dirs for part in p.parts)
    ]

    G = nx.DiGraph()
    file_defs: dict[str, list[dict]] = {}

    for path in files:
        rel = str(path.relative_to(root))
        G.add_node(rel)
        defs, refs = extract_definitions(str(path), repo_root)
        file_defs[rel] = defs
        for ref in refs:
            if ref != rel:
                G.add_edge(rel, ref)

    return G, file_defs


def rank_files(
    G: nx.DiGraph,
    active_files: list[str],
    top_n: int = 20,
) -> list[tuple[str, float]]:
    """Run personalized PageRank and return top_n (file, score) pairs."""
    if len(G) == 0:
        return []

    # Personalization: active files get 10x weight
    total = len(G)
    base_weight = 1.0 / total
    active_set = set(active_files)
    personalization = {
        node: (10.0 / total if node in active_set else base_weight)
        for node in G.nodes
    }
    # Normalize
    total_w = sum(personalization.values())
    personalization = {k: v / total_w for k, v in personalization.items()}

    try:
        scores = nx.pagerank(G, personalization=personalization, max_iter=200)
    except nx.PowerIterationFailedConvergence:
        scores = {n: 1.0 / len(G) for n in G.nodes}

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return ranked[:top_n]


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------

def format_repomap(
    ranked_files: list[tuple[str, float]],
    file_defs: dict[str, list[dict]],
    max_tokens: int = 1000,
) -> str:
    """
    Format ranked files as a condensed tree with definitions.
    Approximates token count as (chars / 4).
    """
    lines: list[str] = []
    char_budget = max_tokens * 4

    # Group files by directory
    by_dir: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for file_path, score in ranked_files:
        dir_part = str(Path(file_path).parent)
        by_dir[dir_part].append((file_path, score))

    for dir_path, dir_files in sorted(by_dir.items()):
        lines.append(f"{dir_path}/")
        for file_path, score in dir_files:
            lines.append(f"  {Path(file_path).name}")
            defs = file_defs.get(file_path, [])

            # Top-level classes first, then functions/methods
            classes = [d for d in defs if d["type"] == "class"]
            functions = [d for d in defs if d["type"] == "function"]
            methods = [d for d in defs if d["type"] == "method"]

            for defn in classes:
                sig = defn.get("signature") or defn["name"]
                lines.append(f"    class {sig}")
                # Methods of this class
                class_methods = [m for m in methods if m.get("parent") == defn["name"]]
                for m in class_methods[:10]:  # cap per-class methods
                    msig = m.get("signature") or m["name"]
                    lines.append(f"      def {msig}")

            for defn in functions[:10]:  # cap top-level functions
                sig = defn.get("signature") or defn["name"]
                lines.append(f"    def {sig}")

            # Check budget
            current_chars = sum(len(l) + 1 for l in lines)
            if current_chars >= char_budget:
                lines.append("  ... (truncated, token budget reached)")
                return "\n".join(lines)

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Generate personalized repository map")
    parser.add_argument("--repo", required=True, help="Path to repository root")
    parser.add_argument(
        "--active-files",
        default="",
        help="Comma-separated list of active files to personalize toward",
    )
    parser.add_argument(
        "--max-tokens", type=int, default=1000, help="Approximate token budget for output"
    )
    parser.add_argument(
        "--top-n", type=int, default=20, help="Max number of files to include"
    )
    args = parser.parse_args()

    active_files = [f.strip() for f in args.active_files.split(",") if f.strip()]

    print("Building reference graph...", file=sys.stderr)
    G, file_defs = build_reference_graph(args.repo)

    print(f"Ranking {len(G)} files...", file=sys.stderr)
    ranked = rank_files(G, active_files, top_n=args.top_n)

    repomap = format_repomap(ranked, file_defs, max_tokens=args.max_tokens)
    print(repomap)


if __name__ == "__main__":
    main()
