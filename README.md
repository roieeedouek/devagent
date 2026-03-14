# DevAgent

An autonomous AI software developer agent built on [OpenClaw](https://github.com/openclaw/openclaw). DevAgent operates as a real team member: picks up GitHub issues and Slack tasks, plans implementations, writes code, opens PRs, monitors CI, and learns from retrospectives.

## Architecture

```
OpenClaw Gateway (Node.js)
  └── Custom Skills
      ├── code-rag      — AST-based codebase indexing & retrieval
      ├── dev-workflow  — Deterministic plan→code→review→ship workflow
      ├── github-dev    — GitHub App: branches, PRs, CI monitoring
      ├── ci-loop       — Self-healing CI failure handler
      └── memory-ext    — Retrospectives and pattern extraction

Infrastructure (Docker)
  ├── Qdrant           — Vector database for code embeddings
  ├── Neo4j            — Code knowledge graph
  └── Sandbox          — Isolated code execution environment
```

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Node.js ≥22
- A GitHub App installed on your target repository
- Slack app with bot and app tokens
- API keys: Anthropic, OpenAI, VoyageAI, Mem0

### Setup

1. Copy and fill in secrets:
   ```bash
   cp .env.example .env
   # Edit .env with your actual keys and config
   ```

2. Fill in team/repo context:
   ```bash
   # Edit openclaw-config/USER.md — replace {REPO_NAME}, {REPO_URL}, etc.
   ```

3. Start all services:
   ```bash
   make setup
   # or: make up
   ```

4. Index your target repository:
   ```bash
   TARGET_REPO_PATH=/path/to/your/repo make index
   ```

5. Verify everything is running:
   ```bash
   make health
   ```

## Usage

Once running, DevAgent:
- Listens on Slack for `@DevAgent` mentions
- Picks up GitHub issues assigned to the agent user
- Follows the `dev-task` workflow: understand → plan → implement → review → ship

### Common Commands

```bash
make up           # Start services
make down         # Stop services
make logs         # Tail agent logs
make health       # Check all service health
make index        # Re-index target repo
make backup-memory # Commit memory files to git
```

## Configuration

| File | Purpose |
|------|---------|
| `openclaw-config/SOUL.md` | Agent identity, coding principles, safety rules |
| `openclaw-config/AGENTS.md` | Boot sequence and operating procedures |
| `openclaw-config/USER.md` | Team and repository context (fill this in) |
| `openclaw-config/MEMORY.md` | Long-term curated memory (populated by agent) |
| `openclaw-config/openclaw.json` | Model routing, tool policies, heartbeat config |

## Development Phases

- **Phase 1** (complete): Foundation — Docker, OpenClaw config, github-dev skill, dev-workflow skill
- **Phase 2**: Codebase Intelligence — Python indexer, chunker, embedder, graph builder, search
- **Phase 3**: Full Workflow — Lobster YAML orchestration, Slack approval gates, CI loop, memory-ext
- **Phase 4**: Learning & Polish — Weekly pattern extraction, cost monitoring, operational runbook

## Security

See `docs/security.md` for the full hardening checklist. Key points:
- Agent runs in Docker, not on host
- GitHub App has minimum permissions on target repo only
- Branch protection requires human approval before merge
- Secrets are never stored in memory files or skill files

## Documentation

- `docs/architecture.md` — Full system architecture
- `docs/security.md` — Security hardening checklist
- `docs/runbook.md` — Operational procedures
- `docs/onboarding.md` — How to onboard the agent to a new repository
