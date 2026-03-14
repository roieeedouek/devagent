# Operational Runbook

## Daily Operations

### Check Agent Health
```bash
make health
```

### View Recent Logs
```bash
make logs
# or last 200 lines:
docker compose logs --tail=200 openclaw
```

### Backup Memory
```bash
make backup-memory
```

---

## Common Situations

### Agent is not responding in Slack

1. Check container is running: `docker compose ps`
2. Check logs for errors: `make logs`
3. Restart the agent: `docker compose restart openclaw`
4. If Slack connection was lost, check `SLACK_APP_TOKEN` (must be `xapp-...`)

### Agent is stuck on a task

1. Check Slack — agent should have posted a status update with what it's stuck on
2. If no update in >15 min, check logs: `make logs`
3. If agent posted "Stuck on..." message, provide the requested input in Slack
4. If logs show repeated errors, the CI fix loop may have hit max attempts — check the branch on GitHub

### CI is failing repeatedly

1. Check the branch on GitHub Actions
2. Download logs: `gh run view {run_id} --log-failed`
3. If the agent has already tried 5 times (see memory log), it should have escalated to Slack
4. Make a manual fix on the branch or close the issue

### Qdrant / Neo4j is down

```bash
# Restart specific service
docker compose restart qdrant
docker compose restart neo4j

# Check health
make health
```

Note: Qdrant data is in the `qdrant-data` Docker volume. Neo4j data is in `neo4j-data`. Restarting preserves data.

### Re-index the repository

If the codebase changed significantly (major refactor, new language added):
```bash
TARGET_REPO_PATH=/path/to/repo make index
```

For incremental updates (after normal commits), the agent handles this automatically via heartbeat.

### Rotate secrets

1. Update `.env` with new values
2. Restart the agent: `docker compose restart openclaw`
3. For GitHub App key rotation: generate new key in GitHub App settings, update `GITHUB_APP_PRIVATE_KEY_PATH`

---

## Maintenance

### Update OpenClaw
```bash
make down
# Update the version in Dockerfile.agent
make rebuild
```

### Archive old memory files
Memory grows over time. Periodically:
```bash
# Archive retrospectives older than 90 days
find openclaw-config/memory/retrospectives -name "*.md" -mtime +90 -exec git mv {} openclaw-config/memory/archive/ \;
git commit -m "chore: archive old retrospectives"
```

### Scale back heartbeat for maintenance mode
Edit `openclaw-config/openclaw.json`:
```json
"heartbeat": {
    "every": "30m",  // was "5m"
    ...
}
```
Then restart: `docker compose restart openclaw`

---

## Emergency: Stop All Agent Activity

```bash
make down
```

This stops all containers. The agent will not respond to Slack or GitHub events until `make up`.

For immediate silence without full shutdown:
```bash
docker compose stop openclaw
# agent containers stop; Qdrant and Neo4j stay up
```
