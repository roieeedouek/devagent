# Security Hardening Checklist

Before deploying to a real repository, verify every item below.

## Deployment

- [ ] OpenClaw runs in Docker, NOT on a personal workstation
- [ ] Docker containers run as non-root users (`agent`, `sandbox`)
- [ ] Docker network `devagent` is internal; sandbox has no public internet access

## GitHub App

- [ ] GitHub App has minimum required permissions (see below)
- [ ] GitHub App is installed only on the target repository — NOT org-wide
- [ ] Branch protection rules require human approval before merge
- [ ] Agent user cannot push directly to `main`/`master`

**Required GitHub App permissions:**
```
Contents:        Read & Write
Issues:          Read & Write
Pull Requests:   Read & Write
Actions:         Read
Metadata:        Read  (required by GitHub)
```

## Secrets Management

- [ ] `.env` is in `.gitignore` and never committed
- [ ] Secrets are NOT in any memory file, SOUL.md, AGENTS.md, or skill file
- [ ] `GITHUB_APP_PRIVATE_KEY_PATH` points to a file outside the repo
- [ ] Neo4j and Qdrant are not exposed on public interfaces

## Agent Configuration

- [ ] `openclaw doctor` reports no risky configurations
- [ ] Tool policies whitelist only needed tools (see `openclaw.json`)
- [ ] Exec approval enabled for destructive commands (`rm -rf`, `git push --force`, etc.)
- [ ] ClawHub auto-install is DISABLED
- [ ] All workspace skills are reviewed and audited
- [ ] AGENTS.md includes prompt injection defense instructions
- [ ] Agent cannot send messages to external users (`message: self-only`)

## CI/CD

- [ ] CI runs in GitHub Actions, not on agent infrastructure
- [ ] Agent cannot merge its own PRs — only open as draft and request review
- [ ] Max 5 CI fix attempts before escalation to human

## Memory

- [ ] Memory files are git-backed for audit trail (`make backup-memory`)
- [ ] Retrospectives do not contain secrets or sensitive data
- [ ] MEMORY.md is reviewed periodically by a human

## Monitoring

- [ ] Agent logs are accessible (`make logs`)
- [ ] Heartbeat health check is running (every 5 min in dev, 30 min in maintenance)
- [ ] Slack channel receives agent status updates
