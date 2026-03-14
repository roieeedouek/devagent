"""
Git-based incremental re-indexing.

Detects changed files via git diff and re-indexes only those files in both
Qdrant (vector store) and Neo4j (code graph). Also handles branch overlays.

Triggers:
  - Post-commit hook (immediate, for agent's own commits)
  - Heartbeat check (every 30 min)

Usage:
    # Re-index specific files
    python incremental.py --repo /path/to/repo --repo-name myrepo \
        --changed-files "src/auth/service.py,src/users/models.py"

    # Auto-detect changes from git diff vs origin/main
    python incremental.py --repo /path/to/repo --repo-name myrepo --auto

    # Branch overlay mode
    python incremental.py --repo /path/to/repo --repo-name myrepo \
        --branch feature/my-branch --auto
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

from neo4j import GraphDatabase
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue

from chunker import chunk_file, EXT_TO_LANG
from embedder import embed_chunks, ensure_collection, delete_chunks_for_file, get_qdrant_client
from graph_builder import extract_graph_data, ingest_nodes, ingest_edges, get_neo4j_session, clear_file_data
from config import config


# ---------------------------------------------------------------------------
# Git helpers
# ---------------------------------------------------------------------------

def get_changed_files(repo_root: str, base_ref: str = "origin/main") -> list[str]:
    """Return list of changed file paths relative to repo root."""
    try:
        result = subprocess.run(
            ["git", "diff", "--name-only", base_ref],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            # Fallback: diff against HEAD
            result = subprocess.run(
                ["git", "diff", "--name-only", "HEAD~1"],
                cwd=repo_root,
                capture_output=True,
                text=True,
                timeout=30,
            )
        lines = [l.strip() for l in result.stdout.splitlines() if l.strip()]
        return lines
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return []


def get_current_branch(repo_root: str) -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.stdout.strip() or "main"
    except Exception:
        return "main"


def is_structural_change(changed_files: list[str]) -> bool:
    """Return True if changes affect file structure (new/deleted files, renames)."""
    result = subprocess.run(
        ["git", "diff", "--name-status", "HEAD~1"],
        capture_output=True,
        text=True,
    )
    for line in result.stdout.splitlines():
        if line and line[0] in ("A", "D", "R"):  # Added, Deleted, Renamed
            return True
    return False


# ---------------------------------------------------------------------------
# Per-file re-indexing
# ---------------------------------------------------------------------------

def reindex_file(
    file_path: str,        # absolute path
    repo_root: str,
    repo_name: str,
    collection_name: str,
    neo4j_session,
) -> None:
    """Re-index a single file: delete old data, re-parse, re-embed, re-insert."""
    path = Path(file_path)
    rel_path = str(path.relative_to(repo_root))

    # Skip unsupported file types
    if path.suffix.lower() not in EXT_TO_LANG:
        return

    print(f"  Re-indexing: {rel_path}", file=sys.stderr)

    qdrant = get_qdrant_client()

    # 1. Delete old Qdrant chunks for this file
    delete_chunks_for_file(qdrant, collection_name, rel_path)

    # 2. Delete old Neo4j nodes for this file
    clear_file_data(neo4j_session, rel_path)

    # Skip if file was deleted
    if not path.exists():
        print(f"    (deleted — removed from index)", file=sys.stderr)
        return

    # 3. Re-chunk
    chunks = chunk_file(str(path), repo_root)
    if not chunks:
        return

    # 4. Re-embed into Qdrant
    from embedder import embed_chunks
    embed_chunks(chunks, repo_name=repo_name, collection_name=collection_name)

    # 5. Re-extract graph data and insert into Neo4j
    nodes, edges = extract_graph_data(str(path), repo_root)
    ingest_nodes(neo4j_session, nodes)
    ingest_edges(neo4j_session, edges)


# ---------------------------------------------------------------------------
# Main incremental pipeline
# ---------------------------------------------------------------------------

def run_incremental(
    repo_root: str,
    repo_name: str,
    changed_files: list[str],
    branch: str | None = None,
) -> None:
    """
    Re-index a list of changed files.

    If branch is provided, uses a branch overlay collection in Qdrant instead
    of the main collection.
    """
    if not changed_files:
        print("No changed files to re-index.", file=sys.stderr)
        return

    start = time.monotonic()

    # Determine collection name
    if branch and branch not in ("main", "master"):
        collection_name = config.branch_collection_name(repo_name, branch)
    else:
        collection_name = config.collection_name(repo_name)

    qdrant = get_qdrant_client()
    ensure_collection(qdrant, collection_name)

    print(
        f"Re-indexing {len(changed_files)} file(s) into '{collection_name}'...",
        file=sys.stderr,
    )

    with get_neo4j_session() as session:
        for changed in changed_files:
            abs_path = str(Path(repo_root) / changed)
            reindex_file(
                file_path=abs_path,
                repo_root=repo_root,
                repo_name=repo_name,
                collection_name=collection_name,
                neo4j_session=session,
            )

    elapsed = time.monotonic() - start
    print(f"Re-indexed {len(changed_files)} file(s) in {elapsed:.1f}s.", file=sys.stderr)

    # Regenerate repo map if structural changes (new/deleted/renamed files)
    if is_structural_change(changed_files):
        print("Structural changes detected — regenerate repo map.", file=sys.stderr)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Incremental git-based re-indexing")
    parser.add_argument("--repo", required=True, help="Path to repository root")
    parser.add_argument("--repo-name", required=True, help="Repository name")
    parser.add_argument(
        "--changed-files",
        help="Comma-separated list of changed files (relative to repo root)",
    )
    parser.add_argument(
        "--auto",
        action="store_true",
        help="Auto-detect changed files from git diff vs origin/main",
    )
    parser.add_argument(
        "--branch",
        help="Branch name for overlay collection (omit for main collection)",
    )
    parser.add_argument(
        "--base-ref",
        default="origin/main",
        help="Git ref to diff against for --auto mode (default: origin/main)",
    )
    args = parser.parse_args()

    if args.auto:
        changed = get_changed_files(args.repo, base_ref=args.base_ref)
        print(f"Detected {len(changed)} changed file(s).", file=sys.stderr)
    elif args.changed_files:
        changed = [f.strip() for f in args.changed_files.split(",") if f.strip()]
    else:
        parser.error("Provide --changed-files or --auto")

    branch = args.branch or (get_current_branch(args.repo) if args.branch is None else None)

    run_incremental(
        repo_root=args.repo,
        repo_name=args.repo_name,
        changed_files=changed,
        branch=branch,
    )


if __name__ == "__main__":
    main()
