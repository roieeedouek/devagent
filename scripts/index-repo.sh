#!/usr/bin/env bash
set -euo pipefail

# Index a target repository into Qdrant and Neo4j.
# Usage: TARGET_REPO_PATH=/path/to/repo bash scripts/index-repo.sh

REPO_PATH="${TARGET_REPO_PATH:?Set TARGET_REPO_PATH to the path of the repository to index}"

if [ ! -d "$REPO_PATH" ]; then
    echo "ERROR: Directory not found: $REPO_PATH"
    exit 1
fi

echo "=== Indexing repository: $REPO_PATH ==="
echo ""

# Run indexer inside the openclaw container (has Python and all deps)
echo "Step 1/3: Parsing and chunking..."
docker compose exec openclaw python3 indexer/src/chunker.py --repo "$REPO_PATH"

echo "Step 2/3: Embedding and storing in Qdrant..."
docker compose exec openclaw python3 indexer/src/embedder.py --repo "$REPO_PATH"

echo "Step 3/3: Building code knowledge graph in Neo4j..."
docker compose exec openclaw python3 indexer/src/graph_builder.py --repo "$REPO_PATH"

echo ""
echo "Generating initial repo map..."
docker compose exec openclaw python3 indexer/src/repomap.py --repo "$REPO_PATH"

echo ""
echo "=== Indexing complete! ==="
