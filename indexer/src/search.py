"""
Hybrid code search: vector (Qdrant) + graph (Neo4j) + BM25 keyword.

Fuses results using Reciprocal Rank Fusion (RRF), deduplicates, and
expands context (imports, parent scope).

Usage:
    python search.py --query "user authentication flow" --repo-name myrepo --mode hybrid --top-k 8
    python search.py --query "what calls process_payment" --repo-name myrepo --mode structural
    python search.py --query "PAYMENT_STATUS_PENDING" --repo-name myrepo --mode identifier
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import voyageai
from neo4j import GraphDatabase
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue

from config import config


class SearchMode(str, Enum):
    SEMANTIC = "semantic"
    STRUCTURAL = "structural"
    IDENTIFIER = "identifier"
    HYBRID = "hybrid"


@dataclass
class SearchResult:
    file_path: str
    line_range: list[int]
    chunk_type: str
    content: str
    language: str
    signature: str | None = None
    parent_scope: str | None = None
    imports: list[str] = field(default_factory=list)
    score: float = 0.0
    source: str = ""   # "vector" | "graph" | "bm25"

    def format(self) -> str:
        lines = [f"### {self.file_path}:{self.line_range[0]}-{self.line_range[1]}"]
        if self.signature:
            lines.append(f"**{self.signature}**")
        if self.parent_scope:
            lines.append(f"_in {self.parent_scope}_")
        lines.append(f"```{self.language}")
        lines.append(self.content.strip())
        lines.append("```")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Vector search (Qdrant)
# ---------------------------------------------------------------------------

def _embed_query(query: str) -> list[float]:
    vo = voyageai.Client(api_key=config.voyage_api_key)
    result = vo.embed(
        [query],
        model=config.voyage_model,
        input_type="query",
        output_dimension=config.voyage_dimensions,
    )
    return result.embeddings[0]


def vector_search(
    query: str, collection_name: str, top_k: int = 20, filters: dict | None = None
) -> list[SearchResult]:
    vector = _embed_query(query)
    client = QdrantClient(url=config.qdrant_url)

    qdrant_filter = None
    if filters:
        must = [
            FieldCondition(key=k, match=MatchValue(value=v))
            for k, v in filters.items()
        ]
        qdrant_filter = Filter(must=must)

    hits = client.search(
        collection_name=collection_name,
        query_vector=vector,
        limit=top_k,
        query_filter=qdrant_filter,
        with_payload=True,
    )

    return [
        SearchResult(
            file_path=h.payload["file_path"],
            line_range=h.payload.get("line_range", [0, 0]),
            chunk_type=h.payload.get("chunk_type", "block"),
            content=h.payload.get("content", ""),
            language=h.payload.get("language", ""),
            signature=h.payload.get("signature"),
            parent_scope=h.payload.get("parent_scope"),
            imports=h.payload.get("imports", []),
            score=h.score,
            source="vector",
        )
        for h in hits
    ]


# ---------------------------------------------------------------------------
# BM25 keyword search (Qdrant scroll + in-process BM25)
# ---------------------------------------------------------------------------

def bm25_search(query: str, collection_name: str, top_k: int = 20) -> list[SearchResult]:
    """
    Retrieve a broad candidate set from Qdrant and rank with BM25.
    Uses rank-bm25 library on the 'content' payload field.
    """
    from rank_bm25 import BM25Okapi

    client = QdrantClient(url=config.qdrant_url)

    # Scroll up to 2000 candidates (adjust for repo size)
    candidates, _ = client.scroll(
        collection_name=collection_name,
        limit=2000,
        with_payload=True,
        with_vectors=False,
    )

    if not candidates:
        return []

    corpus = [c.payload.get("content", "") for c in candidates]
    tokenized = [doc.lower().split() for doc in corpus]
    bm25 = BM25Okapi(tokenized)

    query_tokens = query.lower().split()
    scores = bm25.get_scores(query_tokens)

    # Get top_k indices
    indexed = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)[:top_k]

    results = []
    for idx, score in indexed:
        if score <= 0:
            break
        p = candidates[idx].payload
        results.append(SearchResult(
            file_path=p["file_path"],
            line_range=p.get("line_range", [0, 0]),
            chunk_type=p.get("chunk_type", "block"),
            content=p.get("content", ""),
            language=p.get("language", ""),
            signature=p.get("signature"),
            parent_scope=p.get("parent_scope"),
            imports=p.get("imports", []),
            score=score,
            source="bm25",
        ))

    return results


# ---------------------------------------------------------------------------
# Graph / structural search (Neo4j)
# ---------------------------------------------------------------------------

def structural_search(query: str, top_k: int = 20) -> list[SearchResult]:
    """
    Parse natural language structural queries and translate to Cypher.
    Handles:
      - "what calls X" / "who calls X"
      - "classes that inherit from X"
      - "what does X call" / "dependencies of X"
    """
    driver = GraphDatabase.driver(
        config.neo4j_url,
        auth=(config.neo4j_user, config.neo4j_password),
    )

    cypher, params = _parse_structural_query(query)
    if cypher is None:
        return []

    results = []
    with driver.session() as session:
        rows = session.run(cypher, **params)
        for record in rows:
            node = record.get("n") or record.get("caller") or record.get("dep")
            if node is None:
                continue
            props = dict(node)
            results.append(SearchResult(
                file_path=props.get("file_path", ""),
                line_range=[props.get("line_start", 0), props.get("line_end", 0)],
                chunk_type=props.get("type", "").lower() or "block",
                content=props.get("signature") or props.get("name", ""),
                language=props.get("language", ""),
                signature=props.get("signature"),
                parent_scope=props.get("class_name"),
                score=1.0,
                source="graph",
            ))

    driver.close()
    return results[:top_k]


def _parse_structural_query(query: str) -> tuple[str | None, dict]:
    """
    Translate a natural language structural query to Cypher + params.
    Returns (cypher_query, params_dict) or (None, {}) if unrecognized.
    """
    q = query.lower()

    # "what calls X" / "who calls X" / "callers of X"
    m = re.search(r"(?:what|who) calls? ['\"]?(\w+)['\"]?", q)
    if not m:
        m = re.search(r"callers? of ['\"]?(\w+)['\"]?", q)
    if m:
        name = m.group(1)
        return (
            "MATCH (caller)-[:CALLS]->(f {name: $name}) RETURN caller LIMIT 50",
            {"name": name},
        )

    # "what does X call" / "dependencies of X" / "what X depends on"
    m = re.search(r"(?:what does|dependencies of) ['\"]?(\w+)['\"]?", q)
    if not m:
        m = re.search(r"['\"]?(\w+)['\"]? depends? on", q)
    if m:
        name = m.group(1)
        return (
            "MATCH (f {name: $name})-[:CALLS]->(dep) RETURN dep LIMIT 50",
            {"name": name},
        )

    # "classes that inherit from X" / "subclasses of X"
    m = re.search(r"(?:inherit(?:s)? from|subclasses? of) ['\"]?(\w+)['\"]?", q)
    if m:
        name = m.group(1)
        return (
            "MATCH (sub)-[:INHERITS]->(base {name: $name}) RETURN sub LIMIT 50",
            {"name": name},
        )

    # "implements X" / "classes implementing X"
    m = re.search(r"implement(?:s|ing)? ['\"]?(\w+)['\"]?", q)
    if m:
        name = m.group(1)
        return (
            "MATCH (c)-[:IMPLEMENTS]->(i {name: $name}) RETURN c as n LIMIT 50",
            {"name": name},
        )

    # "find function/class X" — direct name lookup
    m = re.search(r"(?:find|show|get) (?:function|class|method) ['\"]?(\w+)['\"]?", q)
    if m:
        name = m.group(1)
        return (
            "MATCH (n {name: $name}) RETURN n LIMIT 20",
            {"name": name},
        )

    return None, {}


# ---------------------------------------------------------------------------
# Reciprocal Rank Fusion
# ---------------------------------------------------------------------------

def rrf_fuse(
    result_lists: list[list[SearchResult]],
    k: int | None = None,
) -> list[SearchResult]:
    """
    Fuse multiple ranked result lists with RRF.
    score(doc) = sum(1 / (k + rank_i)) across all lists.
    k defaults to config.rrf_k (60).
    """
    rrf_k = k or config.rrf_k
    scores: dict[str, float] = {}
    best: dict[str, SearchResult] = {}

    for result_list in result_lists:
        for rank, result in enumerate(result_list, start=1):
            key = f"{result.file_path}:{result.line_range[0]}:{result.line_range[1]}"
            scores[key] = scores.get(key, 0.0) + 1.0 / (rrf_k + rank)
            if key not in best or result.score > best[key].score:
                best[key] = result

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    fused = []
    for key, rrf_score in ranked:
        result = best[key]
        result.score = rrf_score
        fused.append(result)

    return fused


# ---------------------------------------------------------------------------
# Deduplication & context expansion
# ---------------------------------------------------------------------------

def deduplicate(results: list[SearchResult]) -> list[SearchResult]:
    """Remove results whose line ranges overlap significantly."""
    seen: list[SearchResult] = []
    for r in results:
        overlap = False
        for s in seen:
            if s.file_path == r.file_path:
                # Check for >50% overlap
                r_start, r_end = r.line_range
                s_start, s_end = s.line_range
                overlap_start = max(r_start, s_start)
                overlap_end = min(r_end, s_end)
                if overlap_end > overlap_start:
                    r_len = max(1, r_end - r_start)
                    overlap_pct = (overlap_end - overlap_start) / r_len
                    if overlap_pct > 0.5:
                        overlap = True
                        break
        if not overlap:
            seen.append(r)
    return seen


# ---------------------------------------------------------------------------
# Main search entry point
# ---------------------------------------------------------------------------

def search(
    query: str,
    repo_name: str,
    mode: SearchMode = SearchMode.HYBRID,
    top_k: int | None = None,
    collection_name: str | None = None,
) -> list[SearchResult]:
    k = top_k or config.default_top_k
    coll = collection_name or config.collection_name(repo_name)

    if mode == SearchMode.SEMANTIC:
        results = vector_search(query, coll, top_k=k * 2)
        return deduplicate(results)[:k]

    elif mode == SearchMode.IDENTIFIER:
        results = bm25_search(query, coll, top_k=k * 2)
        return deduplicate(results)[:k]

    elif mode == SearchMode.STRUCTURAL:
        results = structural_search(query, top_k=k * 2)
        return results[:k]

    elif mode == SearchMode.HYBRID:
        vector_results = vector_search(query, coll, top_k=k * 3)
        bm25_results = bm25_search(query, coll, top_k=k * 3)
        graph_results = structural_search(query, top_k=k)

        fused = rrf_fuse([vector_results, bm25_results, graph_results])
        return deduplicate(fused)[:k]

    return []


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Hybrid code search")
    parser.add_argument("--query", "-q", required=True, help="Search query")
    parser.add_argument("--repo-name", required=True, help="Repository name")
    parser.add_argument(
        "--mode",
        choices=[m.value for m in SearchMode],
        default=SearchMode.HYBRID.value,
        help="Search mode (default: hybrid)",
    )
    parser.add_argument("--top-k", type=int, default=None, help="Number of results")
    parser.add_argument("--collection", help="Override Qdrant collection name")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    results = search(
        query=args.query,
        repo_name=args.repo_name,
        mode=SearchMode(args.mode),
        top_k=args.top_k,
        collection_name=args.collection,
    )

    if args.json:
        output = [
            {
                "file_path": r.file_path,
                "line_range": r.line_range,
                "chunk_type": r.chunk_type,
                "signature": r.signature,
                "parent_scope": r.parent_scope,
                "content": r.content,
                "score": r.score,
                "source": r.source,
            }
            for r in results
        ]
        print(json.dumps(output, indent=2))
    else:
        for i, r in enumerate(results, 1):
            print(f"\n--- Result {i} (score={r.score:.4f}, via {r.source}) ---")
            print(r.format())


if __name__ == "__main__":
    main()
