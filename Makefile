.PHONY: up down logs health index backup-memory setup

# Start all services
up:
	docker compose up -d

# Stop all services
down:
	docker compose down

# View logs (follow)
logs:
	docker compose logs -f openclaw

# Run health checks
health:
	bash scripts/health-check.sh

# Initial indexing of target repo (set TARGET_REPO_PATH env var)
index:
	bash scripts/index-repo.sh

# Backup memory files to git
backup-memory:
	bash scripts/backup-memory.sh

# Full environment setup from scratch
setup:
	bash scripts/setup.sh

# Rebuild and restart the agent container
rebuild:
	docker compose up -d --build openclaw

# Open a shell in the sandbox container
sandbox-shell:
	docker compose exec sandbox bash

# Open a shell in the agent container
agent-shell:
	docker compose exec openclaw bash
