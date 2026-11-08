#!/usr/bin/env bash
# System Health Check — comprehensive check of all critical systems
# Runs silently when healthy, alerts on Telegram only when something is broken
set -euo pipefail

HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
TIMESTAMP="$(date '+%Y-%m-%d %H:%M:%S %Z')"
ISSUES=()

echo "=== SYSTEM HEALTH CHECK ==="
echo "Time: $TIMESTAMP"
echo ""

# 1. Gateway
echo -n "1. Gateway: "
if pgrep -f "hermes.*gateway" > /dev/null 2>&1; then
    GATEWAY_PID=$(pgrep -f "hermes.*gateway" | head -1)
    echo "✓ running (PID $GATEWAY_PID)"
else
    echo "✗ DOWN"
    ISSUES+=("Gateway is down")
fi

# 2. Spark vLLM
echo -n "2. Spark vLLM: "
KEY=""
if [[ -f "$HERMES_HOME/.env" ]]; then
    KEY="$(grep -E '^SPARK_VLLM_API_KEY=' "$HERMES_HOME/.env" | tail -1 | cut -d= -f2- | tr -d '\r' || true)"
fi
if [[ -n "$KEY" ]]; then
    CODE=$(curl -sf -m 5 -H "Authorization: Bearer $KEY" http://$SPARK_HOST:8002/v1/models -w '%{http_code}' -o /tmp/vllm-test.json 2>/dev/null || echo "000")
    if [[ "$CODE" == "200" ]] && grep -q Qwen /tmp/vllm-test.json 2>/dev/null; then
        MODEL=$(python3 -c "import json; d=json.load(open('/tmp/vllm-test.json')); print(d['data'][0]['id'])" 2>/dev/null || echo "unknown")
        echo "✓ $MODEL"
    else
        echo "✗ FAILED (HTTP $CODE)"
        ISSUES+=("Spark vLLM unhealthy (HTTP $CODE)")
    fi
else
    echo "✗ NO API KEY"
    ISSUES+=("Spark vLLM API key not found in .env")
fi
rm -f /tmp/vllm-test.json

# 3. Cron Jobs
echo -n "3. Cron Jobs: "
if [[ -f "$HERMES_HOME/cron/executions.db" ]]; then
    ACTIVE=$(python3 -c "
import sqlite3
conn = sqlite3.connect('$HERMES_HOME/cron/executions.db')
c = conn.cursor()
c.execute(\"SELECT COUNT(DISTINCT job_id) FROM executions WHERE finished_at IS NOT NULL AND error IS NULL\")
print(c.fetchone()[0])
conn.close()
" 2>/dev/null || echo "0")
    FAILED=$(python3 -c "
import sqlite3
conn = sqlite3.connect('$HERMES_HOME/cron/executions.db')
c = conn.cursor()
c.execute(\"SELECT COUNT(DISTINCT job_id) FROM executions WHERE error IS NOT NULL\")
print(c.fetchone()[0])
conn.close()
" 2>/dev/null || echo "0")
    echo "✓ $ACTIVE healthy, $FAILED failed in history"
    if (( FAILED > 0 )); then
        ISSUES+=("$FAILED cron job(s) have failed in execution history")
    fi
else
    echo "✗ DB MISSING"
    ISSUES+=("Cron executions.db not found")
fi

# 4. Disk Space
echo -n "4. Disk: "
ROOT_USAGE=$(df / | awk 'NR==2 {print $5}')
USERS_USAGE=$(df /Users | awk 'NR==2 {print $5}')
echo "Root: $ROOT_USAGE, /Users: $USERS_USAGE"
if [[ "$USERS_USAGE" == *9[0-9]% ]] || [[ "$USERS_USAGE" == 100% ]]; then
    ISSUES+=("/Users disk at $USERS_USAGE — critically full")
fi

# 5. Nous Portal
echo -n "5. Nous Portal: "
NOUS_STATUS=$(hermes status 2>/dev/null | grep -A2 "Nous Portal" | grep -c "logged in" || echo "0")
if (( NOUS_STATUS > 0 )); then
    echo "✓ logged in"
else
    echo "✗ not logged in"
    ISSUES+=("Nous Portal not logged in")
fi

# 6. Telegram
echo -n "6. Telegram: "
if [[ -f "$HERMES_HOME/telegram_token" ]] || grep -q "TELEGRAM_BOT_TOKEN" "$HERMES_HOME/.env" 2>/dev/null; then
    echo "✓ configured"
else
    echo "✗ not configured"
fi

# 7. Model
echo -n "7. Model: "
MODEL_LINE=$(hermes status 2>/dev/null | grep 'Model:' || echo "unknown")
echo "$MODEL_LINE"

# 8. Sessions
echo -n "8. Sessions: "
SESSION_COUNT=$(hermes status 2>/dev/null | grep 'Active:' || echo "unknown")
echo "$SESSION_COUNT"

# ---- REPORT ----
echo ""
if (( ${#ISSUES[@]} == 0 )); then
    echo "✅ ALL SYSTEMS HEALTHY"
    exit 0  # silent when healthy
else
    echo "⚠️  ISSUES FOUND:"
    for issue in "${ISSUES[@]}"; do
        echo "  - $issue"
    done
    exit 1
fi
