# Architecture

See `../devagent.md` for the full master context. This file is a quick reference.

## System Overview

```
┌─────────────────────────────────────────────────────────────┐
│              OPENCLAW GATEWAY (Node.js)                      │
│  ┌──────────┐ ┌──────────┐ ┌───────────┐ ┌──────────────┐  │
│  │ Slack    │ │ GitHub   │ │ Session   │ │ Heartbeat/   │  │
│  │ Adapter  │ │ Webhooks │ │ Manager   │ │ Cron Engine  │  │
│  └──────────┘ └──────────┘ └───────────┘ └──────────────┘  │
├─────────────────────────────────────────────────────────────┤
│  CUSTOM SKILLS                                               │
│  ├── code-rag/      AST-based codebase indexing & retrieval │
│  ├── dev-workflow/  Lobster YAML: plan→code→review→ship     │
│  ├── github-dev/    GitHub App: branches, PRs, CI loop      │
│  ├── ci-loop/       Self-healing CI failure handler         │
│  └── memory-ext/    Reflective memory + retrospectives      │
├─────────────────────────────────────────────────────────────┤
│  INFRASTRUCTURE                                              │
│  ┌────────┐ ┌────────┐ ┌────────┐ ┌──────────────────────┐ │
│  │ Qdrant │ │ Neo4j  │ │ Mem0   │ │ Docker Sandbox       │ │
│  │ Vector │ │ Graph  │ │ Plugin │ │ (code exec, tests)   │ │
│  └────────┘ └────────┘ └────────┘ └──────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

## Data Flow

### Task Intake
1. Slack @mention or GitHub issue assignment → OpenClaw session starts
2. Boot sequence runs (SOUL.md → USER.md → MEMORY.md → repo map)
3. `dev-task` workflow triggered

### Code Understanding (code-rag)
```
Repo files → tree-sitter AST → chunker.py → chunks (500-1500 non-ws chars)
         ↓                                         ↓
    graph_builder.py                          embedder.py
         ↓                                         ↓
      Neo4j                                    Qdrant
   (code graph)                           (vector store)

Query time:
  natural language → vector search (Qdrant) ─┐
  structural query → graph traversal (Neo4j)  ├→ RRF fusion → top-k results
  exact name → BM25 keyword search (Qdrant)  ─┘
```

### Development Pipeline
```
understand → plan (Slack approval gate) → implement → review-fix-loop → ship → retrospective
```

## Key Decisions

| Decision | Rationale |
|----------|-----------|
| GitHub App over PAT | Scoped permissions, auto-rotating tokens, installable on specific repos |
| Voyage Code 3 for embeddings | SOTA on code retrieval benchmarks; supports Matryoshka dimensions |
| RRF for result fusion | Simple, parameter-free, proven superior to weighted sum for RAG |
| Cross-model review (GPT-4o) | Independent perspective catches blind spots from the same model that wrote the code |
| Lobster YAML for workflows | Deterministic flow control; LLM handles creative work within steps, not routing |
| Docker sandbox | Prevents accidental system changes during test execution |
