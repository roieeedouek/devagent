"""Indexer configuration — reads from environment variables."""

import os
from dataclasses import dataclass, field


@dataclass
class IndexerConfig:
    # Qdrant
    qdrant_url: str = field(default_factory=lambda: os.environ.get("QDRANT_URL", "http://localhost:6333"))
    qdrant_collection_suffix: str = "_code"

    # Neo4j
    neo4j_url: str = field(default_factory=lambda: os.environ.get("NEO4J_URL", "bolt://localhost:7687"))
    neo4j_user: str = field(default_factory=lambda: os.environ.get("NEO4J_USER", "neo4j"))
    neo4j_password: str = field(default_factory=lambda: os.environ.get("NEO4J_PASSWORD", ""))

    # VoyageAI
    voyage_api_key: str = field(default_factory=lambda: os.environ.get("VOYAGEAI_API_KEY", ""))
    voyage_model: str = "voyage-code-3"
    voyage_dimensions: int = 1024
    voyage_batch_size: int = 128

    # Chunker
    chunk_min_chars: int = 500
    chunk_max_chars: int = 1500
    chunk_overlap_chars: int = 100  # for sliding window fallback

    # Retrieval
    rrf_k: int = 60
    default_top_k: int = 8

    # Supported languages (tree-sitter grammar names)
    supported_languages: tuple[str, ...] = (
        "python",
        "typescript",
        "tsx",
        "javascript",
        "java",
        "go",
        "rust",
    )

    def collection_name(self, repo_name: str) -> str:
        return repo_name.replace("/", "_").replace("-", "_") + self.qdrant_collection_suffix

    def branch_collection_name(self, repo_name: str, branch: str) -> str:
        safe_branch = branch.replace("/", "_").replace("-", "_")
        return self.collection_name(repo_name) + "_" + safe_branch


# Singleton
config = IndexerConfig()
