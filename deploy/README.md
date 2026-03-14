# DevAgent Deployment — Coiotify

Three specialized developer agents, each configured for a different part of the Coiotify stack.

## Agents

| Agent | Repos | Port | Slack Channel |
|-------|-------|------|--------------|
| DevAgent-Frontend | coiotifyfrontend | 18790 | #frontend-dev |
| DevAgent-Backend  | iotBackend | 18791 | #backend-dev |
| DevAgent-IoT      | iotCollector, iotProcessor, iotCommon | 18792 | #iot-services |

All agents share Qdrant (6333), Neo4j (7687), and a sandbox container.

## Setup

### 1. Secrets
```bash
cp .env.example .env
# Fill in all values
```

You need:
- 1 Anthropic API key, 1 OpenAI API key, 1 VoyageAI API key, 1 Mem0 API key
- 1 GitHub App (installed on each repo), with 3 installation IDs
- 3 Slack bots (one per agent/channel), each with a bot token + app token

### 2. Start all agents
```bash
docker compose up -d
```

### 3. Index the repos (run once per agent)
```bash
# Frontend
docker compose exec agent-frontend python3 indexer/src/chunker.py --repo /repos/coiotifyfrontend | \
  docker compose exec -T agent-frontend python3 indexer/src/embedder.py --repo-name coiotifyfrontend --stdin
docker compose exec agent-frontend python3 indexer/src/graph_builder.py --repo /repos/coiotifyfrontend

# Backend
docker compose exec agent-backend python3 indexer/src/chunker.py --repo /repos/iotBackend | \
  docker compose exec -T agent-backend python3 indexer/src/embedder.py --repo-name iotBackend --stdin
docker compose exec agent-backend python3 indexer/src/graph_builder.py --repo /repos/iotBackend

# IoT Services (index all three)
for repo in iotCommon iotCollector iotProcessor; do
  docker compose exec agent-iot python3 indexer/src/chunker.py --repo /repos/$repo | \
    docker compose exec -T agent-iot python3 indexer/src/embedder.py --repo-name $repo --stdin
  docker compose exec agent-iot python3 indexer/src/graph_builder.py --repo /repos/$repo
done
```

### 4. Verify
```bash
docker compose ps
# All 6 containers should show "running"
```

## Agent Config Files

Each agent has its own `openclaw-config/` directory:

```
deploy/
├── frontend/openclaw-config/   SOUL.md, AGENTS.md, USER.md, MEMORY.md, openclaw.json
├── backend/openclaw-config/    SOUL.md, AGENTS.md, USER.md, MEMORY.md, openclaw.json
└── iot-services/openclaw-config/ SOUL.md, AGENTS.md, USER.md, MEMORY.md, openclaw.json
```

## Fill In Placeholders

Before going live, replace these in each USER.md:
- `{name}` (Team Lead, Senior Dev names)
- GitHub repo URLs if different from `roieeedouek/...`

## Logs

```bash
docker compose logs -f agent-frontend
docker compose logs -f agent-backend
docker compose logs -f agent-iot
```
