"""
Voyage Code 3 embedding client.

Reads chunks (from chunker.py or stdin), embeds them in batches, and
stores vectors + metadata in Qdrant.

Usage:
    # Pipe from chunker
    python chunker.py --repo /path/to/repo | python embedder.py --repo-name myrepo

    # From file
    python embedder.py --repo /path/to/repo --repo-name myrepo
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from typing import Any

import voyageai
from qdrant_client import QdrantClient, models
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from chunker import Chunk, chunk_repo
from config import config


# ---------------------------------------------------------------------------
# Qdrant helpers
# ---------------------------------------------------------------------------

def get_qdrant_client() -> QdrantClient:
    return QdrantClient(url=config.qdrant_url)


def ensure_collection(client: QdrantClient, collection_name: str) -> None:
    """Create collection if it doesn't exist, with proper vector config and payload indexes."""
    existing = {c.name for c in client.get_collections().collections}
    if collection_name in existing:
        return

    client.create_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(
            size=config.voyage_dimensions,
            distance=Distance.COSINE,
        ),
    )

    # Payload indexes for fast filtered search
    for field_name, schema_type in [
        ("file_path", models.PayloadSchemaType.KEYWORD),
        ("language", models.PayloadSchemaType.KEYWORD),
        ("chunk_type", models.PayloadSchemaType.KEYWORD),
        ("parent_scope", models.PayloadSchemaType.KEYWORD),
    ]:
        client.create_payload_index(
            collection_name=collection_name,
            field_name=field_name,
            field_schema=schema_type,
        )


def delete_chunks_for_file(client: QdrantClient, collection_name: str, file_path: str) -> None:
    """Remove all chunks belonging to a specific file (for incremental re-indexing)."""
    client.delete(
        collection_name=collection_name,
        points_selector=models.FilterSelector(
            filter=Filter(
                must=[FieldCondition(key="file_path", match=MatchValue(value=file_path))]
            )
        ),
    )


# ---------------------------------------------------------------------------
# Embedding
# ---------------------------------------------------------------------------

def embed_chunks(chunks: list[Chunk], repo_name: str, collection_name: str | None = None) -> None:
    """Embed chunks and upsert into Qdrant."""
    if not chunks:
        return

    vo = voyageai.Client(api_key=config.voyage_api_key)
    client = get_qdrant_client()
    coll = collection_name or config.collection_name(repo_name)
    ensure_collection(client, coll)

    now = datetime.now(timezone.utc).isoformat()
    git_hash = _get_git_hash()

    batch_size = config.voyage_batch_size
    total = len(chunks)
    upserted = 0

    for batch_start in range(0, total, batch_size):
        batch = chunks[batch_start : batch_start + batch_size]
        texts = [c.to_embed_text() for c in batch]

        # Retry with exponential backoff for rate limits
        vectors = _embed_with_retry(vo, texts)

        points = [
            PointStruct(
                id=_chunk_id(chunk, batch_start + i),
                vector=vec,
                payload={
                    "file_path": chunk.file_path,
                    "language": chunk.language,
                    "chunk_type": chunk.chunk_type,
                    "parent_scope": chunk.parent_scope,
                    "signature": chunk.signature,
                    "line_range": chunk.line_range,
                    "imports": chunk.imports,
                    "calls": chunk.calls,
                    "content": chunk.content,   # for BM25 keyword search
                    "last_indexed": now,
                    "git_hash": git_hash,
                },
            )
            for i, (chunk, vec) in enumerate(zip(batch, vectors))
        ]

        client.upsert(collection_name=coll, points=points)
        upserted += len(points)
        print(f"  Embedded {upserted}/{total} chunks...", file=sys.stderr, end="\r")

    print(f"  Embedded {upserted} chunks → collection '{coll}'", file=sys.stderr)


def _embed_with_retry(vo: voyageai.Client, texts: list[str], max_retries: int = 5) -> list[list[float]]:
    """Call Voyage embed API with exponential backoff on rate limit errors."""
    delay = 1.0
    for attempt in range(max_retries):
        try:
            result = vo.embed(
                texts,
                model=config.voyage_model,
                input_type="document",
                output_dimension=config.voyage_dimensions,
            )
            return result.embeddings
        except Exception as e:
            err = str(e).lower()
            if "rate" in err or "429" in err:
                if attempt < max_retries - 1:
                    print(f"\n  Rate limited, retrying in {delay:.0f}s...", file=sys.stderr)
                    time.sleep(delay)
                    delay = min(delay * 2, 60)
                    continue
            raise
    raise RuntimeError("Exceeded max retries for Voyage API")


def _chunk_id(chunk: Chunk, index: int) -> int:
    """Stable integer ID for a chunk based on file path + line range + index."""
    raw = f"{chunk.file_path}:{chunk.line_range[0]}:{chunk.line_range[1]}:{index}"
    # Use a simple hash — Qdrant accepts unsigned 64-bit ints
    return abs(hash(raw)) % (2**63)


def _get_git_hash() -> str:
    try:
        import subprocess
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=5
        )
        return result.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Embed code chunks into Qdrant")
    parser.add_argument("--repo", help="Path to repository (chunks from scratch)")
    parser.add_argument("--repo-name", required=True, help="Repository name for collection naming")
    parser.add_argument("--collection", help="Override collection name")
    parser.add_argument("--stdin", action="store_true", help="Read chunks as JSONL from stdin")
    args = parser.parse_args()

    if args.stdin or not sys.stdin.isatty():
        chunks = [
            Chunk(**json.loads(line))
            for line in sys.stdin
            if line.strip()
        ]
    elif args.repo:
        print(f"Chunking {args.repo}...", file=sys.stderr)
        chunks = chunk_repo(args.repo)
    else:
        parser.error("Provide --repo or pipe chunks via stdin")

    print(f"Embedding {len(chunks)} chunks...", file=sys.stderr)
    embed_chunks(chunks, repo_name=args.repo_name, collection_name=args.collection)


if __name__ == "__main__":
    main()
