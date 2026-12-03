---
name: spark-multi-model-bench
description: Triage, serve, and bench open models on DGX Spark.
---

# Spark multi-model bench

## When to Use
- A new open-weight model (or family) dropped and you must decide whether it fits a DGX Spark or a client's on-prem box — start at "Release triage before any download".
- You need to pull weights, serve one model exclusively on GB10, or benchmark latency/throughput against the current primary.
- A client deliverable hinges on model choice (research engine, deck generation, monitoring jobs) and you need a defensible, sourced recommendation.
- Someone asks whether model A is "comparable to" model B, or which of two candidates should drive the agent loop versus be called for subtasks — start at "Comparability and role assignment".

## Hardware / endpoint
- Host: `thefox@100.106.18.71`
- Default primary API: `http://100.106.18.71:8002/v1`
- Alt ports when testing other models: 8001+
- API key file on Spark: `~/.config/vllm/api_key` (export locally as needed)
- One model at a time on GB10 — stop other `vllm*` containers before serve
- Hermes primary: do not hardcode it here — read it live (config probe in `references/model-comparability-and-role-assignment.md`). `custom:spark` has pointed at different checkpoints and ports across generations; a hardcoded line reads as current fact months later.
- Fallback: nous `x-ai/grok-4.5`
- Long-context swap target on disk: `Qwen/Qwen3.6-35B-A3B-FP8` (131k) — exclusive serve swap; not dual-serve
- Fast short-call swap target: `JetBrains/Mellum2-12B-A2.5B-Instruct`

## Release triage before any download
A newly announced "open source release" is usually a family, and the flagship rarely fits one 128GB Spark. Decide fit on paper first — pulling 300GB to discover the interesting member needs three boxes is the expensive mistake.
1. Verify the premise before analysing it. Search the vendor's own release post, model card, and the HF org models page. A release described from memory may not exist, may be one checkpoint out of four, or may be a plausible-sounding name nobody shipped. Never write the analysis off the description alone.
2. Enumerate every checkpoint in the family from the HF org page (not the blog post), then compute the 4-bit footprint: `params × ~0.55 bytes ≈ GB`. Anything over ~90GB does not fit GB10 with KV-cache headroom.
3. Read the model card's **Limitations** section before the benchmark table. That is where the disqualifying facts live: hallucination rate, destructive agentic actions, reasoning loops, unreliable instruction-following.
4. Map benchmarks to the client's actual tasks, never to the headline index. A model can top an aggregate index and still lose the one axis the client named.
5. Name the weak axis explicitly and hand back a workaround architecture (e.g. small model authors a structured content plan, a deterministic renderer builds the artifact) instead of a verdict of "fits".
6. Close with a **what was NOT verified** list and the exact next step that would close it.

Output contract: verdict in the first paragraph, one table for the family and one per use case, caveats in their own section, absolute path to the written evaluation. No "it depends" openers.

Depth, footprint math, and the vendor-number caveats: `references/open-weight-release-triage.md`.

## Comparability and role assignment
When the question is "is A as good as B" rather than "does A fit", the failure mode is quoting two numbers off different scales.
1. **Stamp the index version.** Artificial Analysis reweights its Intelligence Index between versions and scores move violently — one model reads 40 on v4.1 and 13 on v5.0. Two scores are comparable only if both pages name the same version (v5.0 vs v5.0.1 is close; v4.1 vs v5.0 is not).
2. **Check the checkpoint behind each vendor comparison column.** A launch table's "DeepSeek V4 Flash" row can be the 284B/13B model while the reader's own checkpoint is the 552B/16B later release — same family name, different model, different scores.
3. **Re-read the live AA model page for the model you already run** before comparing. Its current-index score may be far from the number quoted in the press coverage or the vendor table.
4. **Compare on shared concrete benchmarks** (HLE, SWE-bench, Terminal-Bench, Omniscience, MMMU-Pro) and label which are self-reported vendor harnesses versus independent runs.
5. **Read active params, not total.** Loop speed and serving cost follow active params; a dense model is the expensive side of any split.
6. **Assign roles by benchmark cluster, not aggregate score** — the cluster table, role-assignment rules, aux-block probe, and co-residency arithmetic are in `references/model-comparability-and-role-assignment.md`.

Depth: `references/model-comparability-and-role-assignment.md`.

## Images
- Base: `vllm/vllm-openai:cu130-nightly` (vLLM 0.19.2rc1)
- Baked image with Transformers supporting `model_type=mellum`: `vllm-spark-tf515:latest`
- Bake (if lost): install transformers main into a live container, then
  `docker commit <container> vllm-spark-tf515:latest`
- Install override without git in image:
  `pip install https://github.com/huggingface/transformers/archive/refs/heads/main.zip`

## Ops script
`/Users/zacharyporter/Desktop/spark_model_ops.sh` (copy `~/.hermes/scripts/spark_model_ops.sh`)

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
`/Users/zacharyporter/Desktop/model_bench.py` (+ v2 suite run)
- Non-stream default; fallback `content` → `reasoning` for Qwen3 empty content
- Auto-saves JSON under Desktop/bench_results/
- Suite compare: `~/Desktop/bench_results/COMPARE_20260728_suite.md`

## Proven suite (2026-07-28/29, model_bench_v2, 6 tasks × 3, max_tokens=4096)
- Qwen3-Next-80B-FP8: avg total 2.4s, TTFT 0.72s, TPS 36.7, 18/18
- Mellum2-12B: avg total 3.4s, TTFT 1.01s, TPS 36.0, 18/18
- Qwen3.6-35B-FP8: avg total 21.4s, TTFT 6.41s, TPS 48.4, 18/18
- Llama-3.3-70B-FP8 / Hermes-4.3-36B: ~34s avg total, ~3 TPS — removed from disk 2026-07-29
- Qwen3-Next BF16 OOMs; only Instruct-FP8 is serviceable

## On-disk keep
Do not hardcode an inventory here — it goes stale within a week. Read it live before deciding anything:
```bash
ssh spark 'for d in ~/.cache/huggingface/hub/models--*; do printf "%7s MB  %s\n" "$(du -sm $d|cut -f1)" "$(basename $d)"; done | sort -rn'
```
That listing alone is not the library. The shared blob pool `~/.cache/huggingface/hub/blobs` and the non-HF stores (`~/models`, ComfyUI `models/`, whisper.cpp `models/`, runtime rank caches) routinely hold hundreds of GB that no `models--*` dir accounts for — inventory them too, and treat pool files that no snapshot resolves to as orphans (a `models--*` delete leaves them behind). Procedure: the `dgx-spark-vllm-deploy` skill, its `cluster-2node` reference file, section "Pruning idle / duplicate weights".
Keep at most one build per model family: two repo ids can be the same model in different quant builds (`Mia-AiLab/<M>-NVFP4` vs `nvidia/<M>-FP4-Local`) — the one the model's own `start.sh`/`download.sh` names as `STOCK_MODEL_ID` is the keeper, the other is a redundant download. Before pruning any dir, resolve the live inputs from the serving container's ENV plus the recipe's `prepare.sh` (a base repo can be the Engram/table source for a model served from a different repo id), and kill paused `Ts` download wrappers so they cannot resume into the freed space. Full procedure: the two-node cluster reference inside the `dgx-spark-vllm-deploy` skill, section "Pruning idle / duplicate weights".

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
- Download with the host-side `hf` CLI (`pip install -U "huggingface_hub[cli]"` → `~/.local/bin/hf`) instead of a container entrypoint override: blobs land user-owned, so the root-container deletion dance never appears. Keep the docker override only as the fallback when pip is unavailable.
- On a two-node pair, put bulk pulls on the HEAD and never on rank 1: page cache from a multi-hundred-GB download starves the worker's memory gate, breaks the pair, and then blocks its own auto-restart. See the `dgx-spark-vllm-deploy` skill's two-node cluster reference, section "Staging weights while a TP=2 pair is live".
- Unauthenticated HF downloads work for open models but rate-limit; set HF_TOKEN for gated
- Before any primary flip: smoke tool use 3/3 on the live endpoint (structured tool_calls, not raw XML content)
- **Index-version trap:** never compare an AA Intelligence Index score across versions, and never quote a model's score without the version stamp — the index reweights toward agentic and knowledge-work evals between versions, so a model can drop from mid-pack to bottom-quartile with no weights change.
- **Vendor comparison-column trap:** verify which checkpoint a launch table's comparison column actually benchmarks before treating the delta as head-to-head — vendors often compare against the smaller sibling in a family, not the flagship the reader runs.
- Root-owned hub blobs require docker-as-root to delete
- **Context length trap (2026-07-29):** Qwen3-Next+Qwen3.6 both have 131072 architectural context limit. If `max_model_len` is set below 131072, vLLM still enforces the 131072 hard limit. When conversation context grows large (e.g., 122K+ input tokens) and Hermes sends `max_tokens=8192`, the sum can exceed 131072 and every request fails with `VLLMValidationError`. Fix: cap Hermes `max_tokens` to 4096 or lower to leave headroom for accumulated conversation context, OR ensure context compression fires before the conversation approaches 120K+ tokens.
