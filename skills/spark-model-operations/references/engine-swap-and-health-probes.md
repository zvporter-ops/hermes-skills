# Engine swap + health probes (TensorFold-era :8888)

## Swap checklist (single-engine trial repo `~/tensorfold-trial`)

- [ ] `git fetch --all` + `git branch -r` — new engine port may be on a non-main branch; checkout it
- [ ] `source scripts/config.sh` → confirm `IMAGE` tag exists on ghcr (token→tags/list; a missing tag = build path, not pull)
- [ ] `patches_hash` computes to the repo-pinned hash (`.prepared` marker checks fail otherwise)
- [ ] `systemctl --user is-active qwen38-flash-supervisor` is `inactive` before restart (avoid dual owners)
- [ ] `setsid nohup ./start.sh restart > swap-<date>.log 2>&1 &` (detached; poll from later calls)
- [ ] watch: `/v1/models` 200 + GPU GiB climbing in heartbeats; first-start kernel compiles are normal
- [ ] `docker update --restart=unless-stopped qwen38-flash-next-tf` AFTER start (start.sh leaves policy `none`)
- [ ] `tools/toolcheck.py` + `tools/visioncheck.py` + `tools/bench.py` — compare to `tools/results_vllm_baseline_20260929.txt` / prior engine log before claiming parity
- [ ] Mac-side `curl http://$SPARK_HOST:8888/v1/models` (Tailscale path verified, not assumed)
- [ ] rollback one-liner kept in report: `cd ~/tensorfold-trial && git checkout main && ./start.sh restart`

## Healthy endpoint contract (TensorFold :8888, no API key)

- `/v1/models` → **200 unauth**, `{"id":"Qwen3.8-Flash-Next","owned_by":"tensorfold"}` (401 expectation is vLLM-era, stale)
- `/v1/chat/completions` reply carries a `tensorfold` block: `prefill_s, decode_s, rounds, drafts, cached, token_sha` — use it for speed sanity without a separate bench
- `content: null` with `finish_reason: length` = thinking ate `max_tokens`, NOT a dead server. TensorFold serves with `--thinking` on by default.

## Probe bodies

Quick health (thinking off, cheap):

```json
{"model":"Qwen3.8-Flash-Next","max_tokens":32,"temperature":0,
 "chat_template_kwargs":{"enable_thinking":false},
 "messages":[{"role":"user","content":"Reply with exactly: TENSORFOLD_V061_OK"}]}
```

Thinking-on probe needs `max_tokens` ≥ 256 or the reasoning chain exhausts the budget and `content` comes back null with `finish_reason: length` — that is healthy behaviour, re-probe larger before declaring failure.

## Memory gates

- `start.sh` warns under ~103 GiB MemAvailable; stopping the server frees ~105 GiB (it holds it all), so stop→start always clears the gate.
- v0.6.1 `--ple-on-ssd` cut startup estimate from ~102.5 to ~85.4 GiB — an engine that "refuses the window" names one that fits; lower PARALLEL/CONTEXT rather than the memory floor.
