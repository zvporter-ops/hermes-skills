#!/usr/bin/env bash
# Verify Spark vLLM health end-to-end
# Usage: ./verify-spark-health.sh

set -euo pipefail

SPARK_IP="$SPARK_HOST"
SPARK_PORT="8000"
API_KEY="$(grep '^SPARK_VLLM_API_KEY=' ~/.hermes/.env | cut -d= -f2-)"
MODEL="Qwen/Qwen3-Next-80B-A3B-Instruct-FP8"

# 1. Ping
ping -c 2 "$SPARK_IP" > /dev/null

# 2. API model check
response=$(curl -s -H "Authorization: Bearer $API_KEY" "http://$SPARK_IP:$SPARK_PORT/v1/models")
echo "Model API response: $response"
if ! echo "$response" | grep -q "$MODEL"; then
  echo "❌ Model $MODEL not found in API response"
  exit 1
fi

# 3. Health check
health=$(curl -s -H "Authorization: Bearer $API_KEY" "http://$SPARK_IP:$SPARK_PORT/health")
echo "Health API response: $health"
if [[ "$health" != "healthy" ]]; then
  echo "❌ Health endpoint not healthy"
  exit 1
fi

# 4. Inference smoke test
smoke=$(curl -s -H "Authorization: Bearer $API_KEY" "http://$SPARK_IP:$SPARK_PORT/v1/chat/completions" \
  -d '{"model":"'"$MODEL"'","messages":[{"role":"user","content":"BRAIN_OK"}],"max_tokens":8,"temperature":0,"chat_template_kwargs":{"enable_thinking":false}}')

if echo "$smoke" | grep -q '"content":"BRAIN_OK"'; then
  echo "✅ All checks passed: Model loaded, API responsive, inference working"
  exit 0
else
  echo "❌ Inference test failed: Expected 'BRAIN_OK', got: $smoke"
  exit 1
fi