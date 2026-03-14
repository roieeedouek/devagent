#!/usr/bin/env bash
set -euo pipefail

FAILED=0

check() {
    local name="$1"
    local url="$2"
    local expected="${3:-200}"

    status=$(curl -s -o /dev/null -w "%{http_code}" --max-time 5 "$url" 2>/dev/null || echo "000")
    if [ "$status" = "$expected" ]; then
        echo "  [OK] $name ($url)"
    else
        echo "  [FAIL] $name ($url) — HTTP $status"
        FAILED=1
    fi
}

echo "=== DevAgent Health Check ==="
echo ""

echo "Infrastructure:"
check "Qdrant"  "http://localhost:6333/healthz"
check "Neo4j"   "http://localhost:7474"
check "OpenClaw Gateway" "http://localhost:18789/health"

echo ""
echo "Docker containers:"
for svc in openclaw sandbox qdrant neo4j; do
    state=$(docker compose ps --format json 2>/dev/null | python3 -c "
import sys, json
data = sys.stdin.read().strip()
for line in data.splitlines():
    try:
        obj = json.loads(line)
        if '$svc' in obj.get('Service', ''):
            print(obj.get('State', 'unknown'))
            break
    except: pass
" 2>/dev/null || echo "unknown")
    if [ "$state" = "running" ]; then
        echo "  [OK] $svc"
    else
        echo "  [FAIL] $svc — state: $state"
        FAILED=1
    fi
done

echo ""
if [ "$FAILED" -eq 0 ]; then
    echo "All checks passed."
    exit 0
else
    echo "Some checks failed. Run 'make logs' to investigate."
    exit 1
fi
