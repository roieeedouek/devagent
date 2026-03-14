#!/usr/bin/env bash
set -euo pipefail

# Commit memory files to git for audit trail and backup.
# Run periodically (e.g. via cron or make backup-memory).

echo "=== Backing up memory files ==="

# Copy memory from Docker volume to local directory (if using named volume)
# If openclaw-config/ is bind-mounted, files are already local — skip copy.
if docker compose ps openclaw --quiet 2>/dev/null | grep -q .; then
    # Sync memory files from volume to local openclaw-config/memory/ if it exists
    docker compose cp openclaw:/home/agent/.openclaw/workspace/memory/. openclaw-config/memory/ 2>/dev/null || true
fi

# Stage memory files
git add openclaw-config/MEMORY.md 2>/dev/null || true
git add openclaw-config/memory/ 2>/dev/null || true

# Only commit if there are staged changes
if git diff --cached --quiet; then
    echo "No memory changes to backup."
    exit 0
fi

timestamp=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
git commit -m "chore: backup agent memory [$timestamp]"

echo "Memory backed up successfully."
