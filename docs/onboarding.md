# Onboarding DevAgent to a New Repository

Follow these steps to set up DevAgent for a new codebase.

## Prerequisites

- Docker & Docker Compose installed
- GitHub App created and installed on the target repository
- Slack app with bot token and app token
- API keys: Anthropic, OpenAI, VoyageAI, Mem0

## Step 1: Configure Secrets

```bash
cp .env.example .env
```

Edit `.env` and fill in all values. Key fields:
- `TARGET_REPO` — e.g. `myorg/myrepo`
- `GITHUB_APP_ID`, `GITHUB_APP_PRIVATE_KEY_PATH`, `GITHUB_INSTALLATION_ID`
- `SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN`
- `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `VOYAGEAI_API_KEY`
- `MEM0_API_KEY`

## Step 2: Fill in Team Context

Edit `openclaw-config/USER.md` and replace all `{placeholder}` values:
- `{REPO_NAME}` → repository name (matches `TARGET_REPO`)
- `{REPO_URL}` → full GitHub URL
- `{languages}` → e.g. "Python, TypeScript"
- `{pytest / jest / etc.}` → test framework
- Team member names and Slack channel

## Step 3: Update Agent Identity

Edit `openclaw-config/SOUL.md`:
- Replace `{REPO_NAME}` with the actual repo name

## Step 4: Start Services

```bash
make setup
```

This starts OpenClaw, Qdrant, Neo4j, and the sandbox container. Runs health checks.

## Step 5: Index the Repository

Clone the target repository locally, then:

```bash
TARGET_REPO_PATH=/path/to/cloned/repo make index
```

This runs the full indexing pipeline (~5-20 minutes depending on repo size):
1. AST-based chunking of all source files
2. Voyage Code 3 embedding into Qdrant
3. Code knowledge graph construction in Neo4j

## Step 6: Verify Agent is Connected

Check agent logs:
```bash
make logs
```

You should see:
- OpenClaw boot sequence completing
- Agent connecting to Slack
- GitHub App token acquired
- Repo map generated

## Step 7: Test the Connection

In your Slack channel, mention the agent:
```
@DevAgent hey, are you there?
```

The agent should respond with its boot status.

## Step 8: First Task

Assign a simple GitHub issue to the agent user. The agent will:
1. Acknowledge in Slack
2. Search the codebase
3. Post a plan for approval
4. Implement after approval
5. Open a draft PR

## Troubleshooting

| Symptom | Check |
|---------|-------|
| Agent not in Slack | Verify `SLACK_BOT_TOKEN` and `SLACK_APP_TOKEN` |
| GitHub auth fails | Check `GITHUB_APP_ID`, private key path, installation ID |
| Search returns nothing | Run `make index` to (re)index the repo |
| Neo4j connection error | Check `make health`, ensure neo4j container is running |
| Qdrant connection error | Check `make health`, ensure qdrant container is running |
| Agent stuck in CI loop | Check `make logs`, CI may need human intervention |
