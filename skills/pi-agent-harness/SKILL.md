---
name: pi-agent-harness
description: "Wire custom LLM providers to the Pi agent harness (pi.dev)."
version: 1.0.0
platforms: [macos, linux]
---

# Pi Agent Harness

Install and configure the Pi coding agent harness (https://pi.dev). Covers provider setup, custom model wiring, and verification.

## Installation

```bash
npm install -g @earendil-works/pi-coding-agent
which pi          # should point to ~/.local/bin/pi (or npx path)
pi --version      # verify version
```

Configuration lives in `~/.pi/agent/`:
- `settings.json` — theme, changelog state
- `models.json` — custom providers and models (the important one)
- `auth.json` — OAuth credentials (empty when using API keys)
- `sessions/` — session logs (JSONL per conversation)

## Custom Provider Configuration

Add vLLM, Ollama, LM Studio, or any OpenAI-compatible endpoint via `~/.pi/agent/models.json`:

```json
{
  "providers": {
    "<provider_name>": {
      "baseUrl": "http://<host>:<port>/v1",
      "apiKey": "<literal_key>",
      "api": "openai-completions",
      "models": [
        { "id": "<model_id>" }
      ]
    }
  }
}
```

### Field Details

| Field | Required | Notes |
|-------|----------|-------|
| `providers.<name>` | Yes | Your provider label (e.g., `spark`, `ollama`) |
| `baseUrl` | Yes | Full OpenAI-compatible endpoint, **must include `/v1`** |
| `apiKey` | No | Literal key, `$ENV_VAR`, or `!command` for keychain. Omit if using `/login` |
| `api` | Yes | Must be `openai-completions`, `openai-responses`, `anthropic-messages`, or `google-generative-ai` |
| `models[]` | No | Array of model objects with at least an `id` field |

### Model Object Shape

Each model must be an **object** with at least an `id` field:

```json
{ "id": "Qwen/Qwen3.6-35B-A3B-FP8" }
```

Optional fields: `name`, `reasoning`, `input`, `contextWindow`, `maxTokens`, `cost`.

## Supported API Types

| API | Description | Use for |
|-----|-------------|---------|
| `openai-completions` | OpenAI Chat Completions (most compatible) | vLLM, Ollama, LM Studio, SGLang, any OpenAI-compatible server |
| `openai-responses` | OpenAI Responses API | OpenAI Responses endpoint |
| `anthropic-messages` | Anthropic Messages API | Claude via Anthropic |
| `google-generative-ai` | Google Generative AI | Gemini models |

## Adding Additional Models

- Edit `models.json` during a session — no restart needed.
- Models reload when you open `/model` picker.
- To refresh the model catalog immediately: `pi update self`.

## Verification Procedure

1. **Schema check**: `pi --list-models` — should list models under the provider.
   - If it says "Invalid models.json schema" or "providers: must have required properties providers", the file needs the `"providers": {}` wrapper (not a top-level provider object).
2. **Inference test**:
   ```bash
   pi print --model <provider>/<model_id> "Respond with TEST_OK if connected."
   ```
   - Should return `TEST_OK` within 30–60 seconds (Spark inference may take longer).

## Troubleshooting

### "Model not found" after adding to models.json
- Verify `pi --list-models` shows the model under the provider before testing.
- If models.json has errors, `pi --list-models` prints the schema error. Fix and retry.

### models.json schema errors
- **WRONG** — top-level provider keys:
  ```json { "spark": { ... } }  # Error: must have 'providers' property ```
- **RIGHT** — nested under `providers`:
  ```json
  { "providers": { "spark": { ... } } }
  ```
- **WRONG** — string model IDs:
  ```json "models": ["Qwen/Qwen3.6-35B-A3B-FP8"]  # Error: must be object ```
- **RIGHT** — object model IDs:
  ```json
  "models": [{ "id": "Qwen/Qwen3.6-35B-A3B-FP8" }]
  ```

### Spark Flash Next (verified 2026-09-19)
Live exclusive serve is port **8888**, model id **`qwen3.8-flash-next`** (not `:8000` / `Qwen/Qwen3.6-35B-A3B-FP8`). Put this in `~/.pi/agent/models.json`:

```json
{
  "providers": {
    "spark": {
      "baseUrl": "http://$SPARK_HOST:8888/v1",
      "apiKey": "!cat ~/.config/vllm/api_key",
      "api": "openai-completions",
      "models": [
        {
          "id": "qwen3.8-flash-next",
          "name": "Qwen3.8 Flash Next NVFP4",
          "reasoning": false,
          "contextWindow": 262144,
          "maxTokens": 4096
        }
      ]
    }
  }
}
```

Prefer `!cat ~/.config/vllm/api_key` over a literal key. chmod 600 the file. Smoke: `pi --list-models` then `pi print --model spark/qwen3.8-flash-next "..."`.

### vLLM endpoint returns 404
- The root path `/` may return 404. Use the `/v1/models` endpoint for health checks.
- vLLM serve flag `--api-key` requires the key in requests: `Authorization: Bearer <key>`.
- Spark Flash Next health is `http://$SPARK_HOST:8888/health` (not :8000).

### Provider shows in list-models but inference hangs/times out
- First check Spark/vLLM reachability independently: `ssh spark 'ps aux | grep vllm'` and `curl http://<spark-ip>:8000/v1/models -H 'Authorization: Bearer <key>'`.
- Then retry the Pi print test with a longer timeout.
