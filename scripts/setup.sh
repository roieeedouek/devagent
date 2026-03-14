#!/usr/bin/env bash
set -euo pipefail

echo "=== DevAgent Setup ==="

# Check prerequisites
command -v docker >/dev/null 2>&1 || { echo "ERROR: docker is required but not installed."; exit 1; }
command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1 || { echo "ERROR: docker compose is required."; exit 1; }

# Check .env exists
if [ ! -f .env ]; then
    echo "ERROR: .env not found. Copy .env.example and fill in your secrets:"
    echo "  cp .env.example .env"
    exit 1
fi

# Check required env vars are set
required_vars=(
    ANTHROPIC_API_KEY
    GITHUB_APP_ID
    GITHUB_INSTALLATION_ID
    TARGET_REPO
    SLACK_BOT_TOKEN
    SLACK_APP_TOKEN
    NEO4J_PASSWORD
)

echo "Checking required environment variables..."
missing=0
for var in "${required_vars[@]}"; do
    val=$(grep "^${var}=" .env | cut -d= -f2-)
    if [ -z "$val" ] || [[ "$val" == *"..."* ]]; then
        echo "  MISSING: $var"
        missing=1
    fi
done

if [ "$missing" -eq 1 ]; then
    echo "ERROR: Fill in missing variables in .env before running setup."
    exit 1
fi

echo "All required variables present."

# Start infrastructure
echo ""
echo "Starting services..."
docker compose up -d --build

echo ""
echo "Waiting for services to become healthy..."
sleep 10

# Health check
bash scripts/health-check.sh

echo ""
echo "=== Setup complete! ==="
echo ""
echo "Next steps:"
echo "  1. Index your target repository:"
echo "     TARGET_REPO_PATH=/path/to/your/repo make index"
echo "  2. Check agent logs:"
echo "     make logs"
echo "  3. Verify agent is connected to Slack and GitHub"
