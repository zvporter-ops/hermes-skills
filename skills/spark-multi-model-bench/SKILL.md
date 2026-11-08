---
name: spark-multi-model-bench
description: Download, exclusively serve, and benchmark open models on DGX Spark vLLM (Qwen baseline + Mellum2 + gated HF models).
---

# Spark multi-model bench

## Hardware / endpoint
- Host: `$SPARK_USER@$SPARK_HOST`
- Default primary API: `http://$SPARK_HOST:8002/v1`
- Alt ports when testing other models: 8001+
- API key file on Spark: `~/.config/vllm/api_key` (export locally as needed)
- One model at a time on GB10 — stop other `vllm*` containers before serve
- Hermes primary (2026-07-29): `custom:spark` → `Qwen/Qwen3-Next-80B-A3B-Instruct-FP8` @ `:8000`
- Fallback: nous `x-ai/grok-4.5`
- Long-context swap target on disk: `Qwen/Qwen3.6-35B-A3B-FP8` (131k) — exclusive serve swap; not dual-serve
- Fast short-call swap target: `JetBrains/Mellum2-12B-A2.5B-Instruct`

## Images
- Base: `vllm/vllm-openai:cu130-nightly` (vLLM 0.19.2rc1)
- Baked image with Transformers supporting `model_type=mellum`: `vllm-spark-tf515:latest`
- Bake (if lost): install transformers main into a live container, then
  `docker commit <container> vllm-spark-tf515:latest`
- Install override without git in image:
  `pip install https://github.com/huggingface/transformers/archive/refs/heads/main.zip`

## Ops script
`~/Desktop/spark_model_ops.sh` (copy `~/.hermes/scripts/spark_model_ops.sh`)

```bash
./spark_model_ops.sh status
./spark_model_ops.sh download JetBrains/Mellum2-12B-A2.5B-Instruct
./spark_model_ops.sh serve JetBrains/Mellum2-12B-A2.5B-Instruct 8001
./spark_model_ops.sh bench JetBrains/Mellum2-12B-A2.5B-Instruct 8001 3
./spark_model_ops.sh restore-qwen
```

Primary container name in productive use: `vllm-qwen3-next-fp8` on `:8000`.

## Download pitfall
Never rely on docker entrypoint `python3` of stock vllm image without `--entrypoint python3` — stock ENTRYPOINT is `vllm` and crashes without CUDA when used as a forge script host.
Broken CUDA-less entrypoint path is fine with:
`docker run --rm --network=host --entrypoint python3 -v $HOME/.cache/huggingface:/root/.cache/huggingface vllm-spark-tf515:latest -c 'from huggingface_hub import snapshot_download; snapshot_download("ORG/MODEL")'`
Hub dirs written as root by docker — delete with a root container, not bare host rm:
`docker run --rm -v $HOME/.cache/huggingface:/root/.cache/huggingface --entrypoint bash vllm-spark-tf515:latest -lc 'rm -rf /root/.cache/huggingface/hub/models--ORG--NAME'`

## Active routing (post suite 2026-07-28/29)
| Role | Model | Notes |
|---|---|---|
| default primary | Qwen3-Next-80B-A3B-Instruct-FP8 | best latency+quality; max_model_len 32768 |
| long context | Qwen3.6-35B-A3B-FP8 | 131k; highest TPS ~48 |
| fast short path | Mellum2-12B | lowest wall time on short JSON/toolish |
| deleted | Llama-3.1/3.3, Hermes-4.3 | slow ~3 TPS; quality OK, not practical |

## Serve flags that actually work

### Qwen3-Next-80B-FP8 primary (CRITICAL)
```
--tool-call-parser hermes --enable-auto-tool-choice --trust-remote-code
--gpu-memory-utilization 0.85 --max-model-len 32768 --max-num-seqs 128 --enable-prefix-caching
```
Do NOT use `--reasoning-parser qwen3` on this Instruct-FP8: body dumps into `reasoning` and empties `content`.
Do NOT use `--tool-call-parser qwen3_xml` on this model: it emits Hermes-style JSON inside `<tool_call>...</tool_call>`, not Qwen XML `<function=...>`. Smoke verifies structured `tool_calls` 3/3 only with hermes parser.
Cold start ~10–12 min (76G FP8 load + compile + CUDA graphs).

### Mellum2
```
--reasoning-parser qwen3 --tool-call-parser hermes --enable-auto-tool-choice --trust-remote-code
--gpu-memory-utilization 0.85 --max-model-len 131072 --max-num-seqs 128 --enable-prefix-caching
```

### Qwen3.6-35B-FP8 baseline
```
--reasoning-parser qwen3 --tool-call-parser qwen3_xml --enable-auto-tool-choice --trust-remote-code
--max-model-len 131072
```

## Bench tool
`~/Desktop/model_bench.py` (+ v2 suite run)
- Non-stream default; fallback `content` → `reasoning` for Qwen3 empty content
- Auto-saves JSON under Desktop/bench_results/
- Suite compare: `~/Desktop/bench_results/COMPARE_20260728_suite.md`

## Proven suite (2026-07-28/29, model_bench_v2, 6 tasks × 3, max_tokens=4096)
- Qwen3-Next-80B-FP8: avg total 2.4s, TTFT 0.72s, TPS 36.7, 18/18
- Mellum2-12B: avg total 3.4s, TTFT 1.01s, TPS 36.0, 18/18
- Qwen3.6-35B-FP8: avg total 21.4s, TTFT 6.41s, TPS 48.4, 18/18
- Llama-3.3-70B-FP8 / Hermes-4.3-36B: ~34s avg total, ~3 TPS — removed from disk 2026-07-29
- Qwen3-Next BF16 OOMs; only Instruct-FP8 is serviceable

## On-disk keep (after 2026-07-29 cleanup)
- Mellum2 ~23G
- Qwen3.6-35B-FP8 ~35G
- Qwen3-Next-80B-Instruct-FP8 ~77G (served)
- Qwen3-Next-80B-Instruct BF16 ~149G (unused; candidate to delete later)

## Harness discipline for remote benchmarks (2026-09-29 SPEED-Bench incident, flash-next)
- Never trust a background/ssh envelope as success: `ssh 'cmd | tee log'` reports tee's status (exit 0 over remote rc=127). Evidence = artifacts: run.log, counter deltas, report file, record counts.
- New log dir per generation (logs_c8 vs logs): stale logs from failed generations impersonate fresh evidence and send you debugging ghosts.
- Put a wall-clock lie-detector in: stamp start/end; a '1200-request' pass that finished in seconds is fabricated or dead.
- Gates must be capable of failing: md5-compare only when BOTH hashes are non-empty and the file passed `test -s` (empty==empty is a vacuous pass); grep patterns starting with `-` need `grep -qF -e "$pat"` or grep eats them as flags.
- Container vs host paths: inside `docker exec ... bash -lc` only /work exists; `cd /home/...` there = 'No such file or directory'. Fixing a path bug then regenerating the script can silently re-introduce it — re-audit after any regeneration.
- `df -BG` yields '2102G' (non-numeric) and breaks `-ge` gates; use `df -B1` for byte comparisons.
- First-ever dataset-backed bench run downloads tens of GB before measuring anything — minutes of apparent ssh 'hang' is legit. Before blaming the network: timed probe (`ping -c 5`, `time ssh ... echo OK` with ConnectTimeout+BatchMode). 2026-09-29 measured 0% loss / 0.7s rtt on the tailscale plane and the real fault was harness-side each time.
- HF dataset caches persist on disk across relaunches (hf_cache under the workdir), so a relaunched run resumes downloads rather than restarting them — but never run two generations concurrently against the same :8888.

## Pitfalls
- Do not run two vLLM containers with --gpus all simultaneously
- Transformers 5.6.0 rejects mellum architecture — use baked tf515 image
- Host has no huggingface-cli; use docker entrypoint override for downloads
- Unauthenticated HF downloads work for open models but rate-limit; set HF_TOKEN for gated
- Before any primary flip: smoke tool use 3/3 on the live endpoint (structured tool_calls, not raw XML content)
- Root-owned hub blobs require docker-as-root to delete
- **Context length trap (2026-07-29):** Qwen3-Next+Qwen3.6 both have 131072 architectural context limit. If `max_model_len` is set below 131072, vLLM still enforces the 131072 hard limit. When conversation context grows large (e.g., 122K+ input tokens) and Hermes sends `max_tokens=8192`, the sum can exceed 131072 and every request fails with `VLLMValidationError`. Fix: cap Hermes `max_tokens` to 4096 or lower to leave headroom for accumulated conversation context, OR ensure context compression fires before the conversation approaches 120K+ tokens.
