# Post-reboot Spark brain health

Use when: user rebooted Spark, asks if brain/vLLM/Flash-Next is up, or Hermes fell back mid-session after LAN blip.

## Fast sequence (split commands)

Do not pack env-sourcing + multi-hop Bearer curls + long sleep loops into one SSH if the agent terminal times out (~420s). Prefer:

1. `ping -c 3 $SPARK_HOST`
2. `ssh spark 'echo SSH_OK; hostname; uptime; date -Is'`
3. `ssh spark 'systemctl --user is-active qwen38-flash-supervisor; loginctl show-user $SPARK_USER -p Linger'`
4. `ssh spark "docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'"`
5. `ssh spark 'journalctl --user -u qwen38-flash-supervisor --no-pager -n 20; ls -t /home/$SPARK_USER/models/Qwen3.8-Flash-Next-Single-DGX-Spark/logs/supervise-start-*.log | head -2'`
6. `ssh spark 'docker logs --tail 40 vllm-fn-tp1 2>&1'` — wait for startup complete if still loading shards
7. On-box API (extract `VLLM_API_KEY` from recipe `.env` EXTRA_DOCKER_ARGS; never print it):
   - Bearer `/health` on `:8888` → 200
   - unauth `/v1/models` → 401
   - authed `/v1/models` → id `qwen3.8-flash-next`
   - authed chat thinking-off → content contains `FLASH_NEXT_OK`

## Expected healthy topology

- Host: `spark-ac9d` / Tailscale `$SPARK_HOST`
- Container: `vllm-fn-tp1`, image `vllm/vllm-openai:qwen38-flash-next`
- NetworkMode=host; **no** docker `--restart` (supervisor owns restarts)
- Listen: `0.0.0.0:8888`
- Persist: user units `qwen38-flash-supervisor` + timers; linger yes
- Manual stop: recipe `./stop.sh` → `logs/stopping` first line `manual` holds forever

## Serve flags to recognize as correct primary

From `docker inspect vllm-fn-tp1` Cmd (do not re-print live API key):

- model root `Mia-AiLab/Qwen3.8-Flash-Next-NVFP4`
- `--served-model-name qwen3.8-flash-next`
- `--gpu-memory-utilization 0.786`
- `--max-model-len 262144`
- `--max-num-seqs 4`
- `--kv-cache-dtype fp8`
- MTP speculative-config `num_speculative_tokens`: 3
- `--enable-prompt-tokens-details`
- `--reasoning-parser qwen3`
- `--tool-call-parser qwen3_coder`
- `--enable-auto-tool-choice`
- env `VLLM_MTP_DRAFT_VOCAB=/root/draft_vocab.txt`

Wrong for this primary: tool parser `hermes`; dual owners (`@reboot` + supervisor); NVIDIA `TP1_MODEL_ID` unless user requested it.

## Qwen empty content illusion

Symptom: HTTP 200 chat, `content: null`, `finish_reason: length`, tokens only in `message.reasoning`.

Cause: thinking/reasoning path ate `max_tokens`.

Fix smoke:

```json
{
  "model": "qwen3.8-flash-next",
  "messages": [{"role": "user", "content": "Reply with exactly: FLASH_NEXT_OK"}],
  "max_tokens": 32,
  "temperature": 0,
  "chat_template_kwargs": {"enable_thinking": false}
}
```

Pass only when `choices[0].message.content` contains `FLASH_NEXT_OK`.

## Load timing reference (Flash-Next)

- Cold start / supervisor relaunch wall: **~11–13 min** to `/health` 200
- PLE offload attach early; main worker safetensors 35/35 dominates
- KV ~16+ GiB / ~1.0M+ tokens / ~4.1–4.2× concurrency at 262k

If health is 000 while logs still show shard loading, report BOOTING not DOWN. Supervisor should not emergency-stop mid-load when load/adopt gates work.

## GB10 smi quirks

- GPU name `NVIDIA GB10` OK
- `memory.used` / `memory.total` may be `[N/A]` — ignore for health
- Prefer vLLM log memory lines and temp/util

## Evidence board template

```
[1] LAN — DONE/FAIL
[2] SSH/uptime —
[3] supervisor active + linger —
[4] container running host-net :8888 —
[5] load complete (not mid-shard) —
[6] /health 200 + models authed + unauth 401 —
[7] FLASH_NEXT_OK content (thinking off) —
[8] Mac path (optional; only if curl/script actually ran) —
```

## What not to claim

- Do not mark DONE on intention or plan
- Do not invent Mac→:8888 200 if agent denied Mac curl
- Do not treat spare stopped qwen38/`vllm-spark` as primary failure
- Do not force-start while `logs/stopping` is manual
