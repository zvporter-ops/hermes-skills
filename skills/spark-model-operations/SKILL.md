---
name: spark-model-operations
description: Debug, verify, and troubleshoot model downloads and benchmark runs on the Spark server ($SPARK_HOST).
---

# Remote Model Operations on Spark

Debug, verify, and troubleshoot model downloads and benchmark runs on the Spark server ($SPARK_HOST).

## Environment

- **Host:** Spark ($SPARK_HOST), user `$SPARK_USER`
- **Primary brain (Oct 2026+):** TensorFold recipe repo cloned at `~/tensorfold-trial`; container `qwen38-flash-next-tf`, port 8888, model id `qwen3.8-flash-next`. The recipe pins one TensorFold engine version; newer engine ports can land on a NON-main branch (check `git branch -r` before concluding "no update").
- **Legacy vLLM (superseded):** container `vllm-spark` on port 8000 (`vllm/vllm-openai:cu130-nightly`, Qwen3.6-35B-A3B-FP8); bake `vllm-spark-tf515:latest` (Hermes/Mellum experiments).
- **HF cache:** bind-mounted `/home/thefox/.cache/huggingface` → `/root/.cache/huggingface` inside container
- **API key:** Spark `~/.config/vllm/api_key`; Hermes Mac `SPARK_VLLM_API_KEY` in `~/.hermes/.env`. Unauth 401 = normal/healthy.
- **Boot persist:** crontab `@reboot /home/thefox/spark-vllm/run-vllm.sh`; container `--restart unless-stopped`; log `/home/thefox/spark-vllm/run.log`. Mac probe: `~/.hermes/scripts/spark-vllm-health.sh` (silent when ok).

## Post-reboot brain health (do this first)

When user says Spark restarted / "brain health" / "is the brain up":

1. **Split probes** — one purpose per command. Fat multi-stage scripts (env source + Bearer + many curls) often hit agent terminal hardline/deny even with full permission. Prefer on-box curls over SSH once host is up.
2. **Order:** ping → SSH uptime → `docker ps -a` → GPU/persistenced → `docker logs --tail` load progress → localhost API on Spark → optional Mac health script.
3. **Still loading ≠ down.** Shards take ~3–5 min after reboot. Ready = `Application startup complete` + `/health 200`.
4. **Pass criteria (evidence in same reply):** ping OK; brain container (`qwen38-flash-next-tf` under TensorFold, `vllm-spark` legacy) running host-net unless-stopped OOM=false; load finished in logs; `/v1/models` 200 answers **unauth** on TensorFold (401/403 = key-gate era, stale) and lists the served id with `owned_by: tensorfold`; chat probe returns non-empty `content` (e.g. `TENSORFOLD_V061_OK`). 4b. **A `content: null` + `finish_reason: length` reply with a small `max_tokens` is NOT a dead brain** — thinking ate the budget. Re-probe with `max_tokens` ≥256 or `"chat_template_kwargs":{"enable_thinking":false}`; if both fail, the model answers fine on the second probe.
5. **Qwen thinking empty-content trap:** bare chat can fill `message.reasoning` and leave `content: null` with `finish_reason=length`. Not a dead brain. Retry with `"chat_template_kwargs":{"enable_thinking":false}`. Hermes spark provider must keep thinking off.
6. **PortBindings empty is OK** under NetworkMode=host — check `ss -lntp | grep 8000`, not `docker port`.
7. **GB10 nvidia-smi:** name/temp/util OK; memory fields may be `[N/A]` — use vLLM log GiB lines instead.
8. **If Mac curl/script agent-blocked:** report on-box results as primary; give user `bash ~/.hermes/scripts/spark-vllm-health.sh` for Mac path — do not claim Mac→LAN verified without output.

Full probe recipes: `references/post-reboot-brain-health.md`

For "why is it queued" / "how many streams is this build" / dashboard slot numbers, the procedure lives in `dgx-spark-vllm-deploy` ("Reading live concurrency") — lanes come from `--parallel`, and queueing is KV-position admission, not lane admission.

## Recipe Repo + Engine Drift Audit

When asked to "review the repo / engine, check for updates":

1. Fetch and compare against the remote: `git -C ~/tensorfold-trial fetch --all`, then `git status -sb` and `git branch -r`. The local clone may be behind `origin/main` (fast-forward is safe for docs-only commits) or missing a branch that carries a whole new engine port with its own `docs/*.md` measurements. Read the `scripts/config.sh` diff, not commit titles.
2. Compare the live container to what the repo assumes: `docker inspect <name> --format '{{.Config.Image}}'` vs `scripts/config.sh` defaults (`TF_VERSION`, `IMAGE`, `GHCR_IMAGE`). "Repo moved to engine vX, server runs vY" is the answer a drift audit must produce — not a bug to file.
3. Never treat an earlier note/wiki that states a config value (restart policy, flags) as evidence — re-probe the live container. Notes outlive the state they describe. When comparing repo defaults to the live build, read `scripts/local.sh` as well as `scripts/config.sh`: `local.sh` is sourced AFTER `config.sh`, so a preset there silently wins and the live value can differ from the recipe default with no engine drift at all (a preset written for a desktop-on head keeps the window halved after the head goes headless). Quote the override as the reason, not the engine.
4. Remote registry checks need a token before the listing: `curl -s "https://ghcr.io/token?service=registry.docker.io&scope=repository:<org>/<repo>:pull"` then `curl -H "Authorization: Bearer $TOK" https://ghcr.io/v2/<org>/<repo>/tags/list`. `/v2/.../tags/list` without the token returns 401 UNAUTHORIZED — that means "auth required", NOT "no images exist".
5. HF model renames answer with a 307 redirect: call `curl -sL` on `/api/models/<org>/<name>` (without `-L` you receive redirect text, not JSON). The redirect target is the current org; compare its live `sha` against the local snapshot hash dir under `~/.cache/huggingface/hub/models--<org>--<name>/snapshots/` to tell whether the cached checkpoint is stale.

## Engine Version Swap (e.g. TensorFold v0.3.x → v0.6.x)

The whole chain is scripted — do not hand-drive docker/HF pulls. Order that works:

1. `git -C ~/tensorfold-trial fetch --all` — the new engine port may live on a non-main branch (`git branch -r`); checkout it. Verify `scripts/config.sh` `IMAGE`/`patches_hash()` against ghcr tags **before** touching the live server; a missing ghcr tag means the image would BUILD (slow) instead of pull.
2. Read the new `start.sh` fully once — its `PREPARED_MARKER` (`~/.cache/tensorfold-qwen38/.prepared`, `model=…(present) image=…(hash) patches=…`) is what triggers prepare.sh; mismatch triggers image pull + possible kernel recompile.
3. Launch detached: `setsid nohup ./start.sh restart > swap-<date>.log 2>&1 &` over one SSH, then poll the log + `/v1/models` from later calls (one SSH under ~600s; don't block the terminal on a 3-min load).
4. First start after an update compiles CUDA extensions (~2 min extra) — that is NOT a hang; `nvidia-smi` compute-apps GiB climbing (6.8 → 79) proves progress.
5. After the server answers: `docker update --restart=unless-stopped qwen38-flash-next-tf`. `start.sh` does NOT recreate the container with a restart policy and crontab `@reboot` targets the dead vLLM `run-vllm.sh` path — without this line a Spark reboot leaves the brain down.
6. Re-verify with repo tools (they live in `tools/`): `toolcheck.py`, `visioncheck.py`, `bench.py` (append run to `tools/results_*` / `logs/`), and compare decode/prefill against the previous engine's baseline file before declaring parity; short-prompt prefill dropping while decode stays flat can still be a correct engine swap (measure, don't assume).
7. Rollback is always `git checkout main && ./start.sh restart` — old engine image stays on disk; keep that one-liner in the closing report.

Full checklist + probe JSON bodies: `references/engine-swap-and-health-probes.md`

## Remote Probe Hygiene

- Keep remote one-liners quote-flat: an awk/python -c with escaped inner quotes inside `ssh '...'` breaks on nesting. Prefer simple tools (`free -h`, `tail -1`, `cut`) over remote awk/python.
- Never wrap a remote command in a trailing `| tail`/`| head`: the shell reports the LAST pipeline member's exit code, so the real command's failure hides behind the pager's success.
- Derive port and model id live (`docker ps`, `curl :PORT/v1/models`) before reusing any hard-coded probe below — engine swaps move both (8000/8002 vLLM era → 8888 TensorFold).
- Empty probe output is NOT absence. Chained pipes and glob mismatches inside `ssh '...'` return empty on their OWN error, reading as "file missing" (a full day of relaunches once ran off a state-file entry claiming complete blobs were missing, written after an empty `find|xargs` chain). Re-verify absence with a fresh, simple probe (`du -sh <path>` alone; `pgrep -af` for liveness) before recording "missing/dead" anywhere.
- A `DRY_RUN=1` pass of a cluster recipe never creates or mounts docker volumes — never log dry-run passes as "preflight/mount path verified". Only real (non-dry) runs touch volumes and cross-host mounts.
- Distinguish refetch-loops from progress: sample the blob dir twice, `du -sm` ~45–60 s apart, and check `pgrep -af` for live downloader processes. Flat/free-space-falling disk with no phase progress = refunnel, not slow progress.

## Checking Active Processes

```bash
ssh $SPARK_USER@$SPARK_HOST "ps aux | grep -i 'model_bench\|benchmark' | grep -v grep"
ssh $SPARK_USER@$SPARK_HOST "docker ps --filter 'status=running' --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'"
```

## Checking Download Status

Download logs live in `/home/thefox/*.log`. Key files:
- `qwen3next_fp8_download.log` — Qwen3-Next-80B-A3B-Instruct-FP8
- `llama33_download2.log` — Llama 3.3-70B-Instruct (authenticated)
- `llama_download.log` / `llama33_download.log` — Llama gated attempts
- `hermes_download.log` — Hermes-4.3-36B
- `setup_mellum2.log` — Mellum2 vLLM setup

### Verifying downloads: check BOTH log AND cache

A download log can say "DOWNLOADED" and report a size, but the cache may be empty. This happened with Llama 3.3 — log claimed 282GB success but 0 files in cache.

```bash
# 1. Check log for completion marker
ssh $SPARK_USER@$SPARK_HOST "grep 'DOWNLOADED' /home/thefox/qwen3next_fp8_download.log"

# 2. Verify blobs exist INSIDE docker (cache is bind-mounted into container)
ssh $SPARK_USER@$SPARK_HOST "docker exec vllm-spark find /root/.cache/huggingface/hub/models--Qwen--Qwen3-Next-80B-A3B-Instruct-FP8 -type f | wc -l"

# 3. Check size
ssh $SPARK_USER@$SPARK_HOST "docker exec vllm-spark du -sh /root/.cache/huggingface/hub/models--Qwen--Qwen3-Next-80B-A3B-Instruct-FP8/"

# 4. Also check on HOST (some downloads may have written to host cache directly)
ssh $SPARK_USER@$SPARK_HOST "ls -la /home/thefox/.cache/huggingface/hub/models--*/ 2>/dev/null"
```

## Common Failure Patterns

### False-positive download completion
Log says DOWNLOADED + SIZE but `find -type f` returns 0 files.
- **Cause:** Script printed success message without actually downloading (broken download command, wrong cache path, or silent auth failure).
- **Fix:** Verify blob file count inside the container. Compare with a known-good download.

### Gated repo 403
Llama models require acceptance of license at llama.com + HF token.
- **Sign:** `403 Forbidden` / `GatedRepoError` in log.
- **Fix:** Ensure `HUGGING_FACE_HUB_TOKEN` is set inside the container. The `vllm-spark` container has an empty token — gated repos will fail unless explicitly passed.

### HF token empty in container
- **Check:** `docker exec vllm-spark env | grep -i token`
- **Sign:** Empty value like `HUGGING_FACE_HUB_TOKEN=`.
- **Fix:** Pass token via `docker run -e HUGGING_FACE_HUB_TOKEN=...` or set in the container image.

### Mellum2 vLLM device detection failure
- **Sign:** `RuntimeError: Failed to infer device type` in vLLM startup.
- **Cause:** vLLM can't detect GPU type inside container on this ARM setup.
- **Note:** Mellum2 container (`vllm-mellum2`) was created on port 8001 but never successfully started. Weights were cached (23GB) but server won't launch.

### Benchmark timeouts
- **Sign:** `model_bench.py` commands timeout after 60s, especially on JSON output and summarization tasks.
- **Cause:** Large models like Nemotron-3-Super (120B MoE) have high latency; default timeout in benchmark script may be insufficient for complex tasks.
- **Fix:** 
  1. Run individual tasks with `--task <taskname> --iterations 1` to isolate issues
  2. Increase timeout by modifying the benchmark script or using `--max-tokens` to reduce response length
  3. Ensure model is healthy with `/health` endpoint before benchmarking
  4. Consider reducing `max_model_len` or `--max-num-seqs` for better latency on large MoE models

## Multi-Spark (Cluster) Staging & Launch Gates

- **Cluster launch is a SWAP, not an addition.** The serving port is single-tenant and the memory budget is zero-sum: a TP2 pair needs ~98–104 GiB per rank, so pair + solo model (~85–88 GiB) cannot coexist on one 128 GB unified-memory Spark, and TensorFold recipes for pair-only checkpoints have no single-Spark mode. When told "make them work together WITHOUT swapping the model," stage files up to the file-complete boundary, then STOP and state the physical gate — do not loop staging or relaunches that can never launch.
- **`hf download` does not append across restarts.** Each restart writes a FRESH `.incomplete` temp per file (no resume of the old temp). A relaunch window shorter than the largest file's download time refetches that file from zero forever — the classic "chain never ends + disk draining" signature. Fix = one window long enough for the biggest file, or one-file-per-window; never blind window relaunches.
- **`docker volume create --opt type=nfs` can succeed while NOTHING listens on the server** (mount is lazy, resolved at container start). `failed to mount local volume ... connection refused` means head runs no NFS server: check `:2049` listener, `/proc/fs/nfs/exports`, `showmount -e <head>` on the HEAD side before suspecting the worker's `mount.nfs`. Recipes also offer a no-NFS alternative (rsync local-copy to worker + host-path bind volume + `PREPARE=0`) — not only rootless, also FASTER at runtime (decode does ~70 random 4 KiB reads per round; NFS ≈940 µs vs local disk ≈90 µs per read).
- **When the blocker becomes structural, pause the relaunch cron.** A keeper/watchdog cron that refires a chain into a wall (files complete, wrong phase, or launch-gated) is drain, not protection — pause or repoint it and say so in the report; idle re-fires also burn the window budget.

Full two-Spark staging recipe (file inventory layout, worker-copy paths, rank-cache builder): `references/two-spark-cluster-staging.md`

## Verification Checklist

When reporting download status, always include:
1. Log completion marker (`grep DOWNLOADED`)
2. Actual file count inside docker (`find -type f | wc -l`)
3. Cache size (`du -sh`)
4. Docker container status (`docker ps`)
5. Disk space on host (`df -h /`)
6. For Qwen3-Next: `curl -H "Authorization: Bearer ..." http://$SPARK_HOST:8002/v1/models | grep -q 'Qwen/Qwen3-Next-80B-A3B-Instruct-FP8'` (confirms model is loaded and API is responsive)
7. For health check: `curl -H "Authorization: Bearer ..." http://$SPARK_HOST:8002/v1/chat/completions -d '{"model":"Qwen/Qwen3-Next-80B-A3B-Instruct-FP8","messages":[{"role":"user","content":"BRAIN_OK"}],"max_tokens":8,"temperature":0,"chat_template_kwargs":{"enable_thinking":false}}' | grep -q 'BRAIN_OK'` (confirms inference works)

## Docker Cache Visibility Gotcha

HF cache is bind-mounted from the host (`/home/thefox/.cache/huggingface` → `/root/.cache/huggingface` inside container). **You cannot check the cache from the host filesystem alone** — the model blobs live inside the Docker image's layer + bind mount. Always verify using `docker exec` even when you can `ls /home/thefox/.cache/` on the host. If the host path is empty but the container has files, the download wrote into the Docker layer.

## Mellum2 Download Script Failure Pattern (Jul 25)

`setup_mellum2.log` showed: `vllm: error: unrecognized arguments: --download-only` followed by a vLLM serve path crash (`RuntimeError: Failed to infer device type`). **The model was still cached** (23GB) despite the script error. The vLLM serve step failed because the ARM setup can't infer the device type inside the container, but the `huggingface-cli download` fallback succeeded.

**Lesson:** For Mellum2 on Spark, `huggingface-cli download` works as a fallback even when vLLM CLI is broken. The container can start on a separate port (8001) but the GPU type inference fails — the model is cached but the server won't launch on this ARM hardware setup.

## Qwen3-Next-FP8 Clean Exit Pattern (Jul 29)

The `vllm-qwen3-next-fp8` container ran for ~16 hours then exited with code 0. Logs show:
```
Shutdown initiated (timeout=0)
Shutdown complete
```
Last HTTP activity was normal health checks and `GET /v1/models 200 OK`. **A clean exit with 0 files still in cache is expected** — the container was likely restarted or manually stopped. The model blobs remain in the image layer.

**Key distinction:** `docker ps` shows `Exited (0) 16 hours ago` — this is a normal exit, not a crash. Compare with crashes which show `Exit (1)` or `Exited (error)` with error messages in `docker logs`.

## Download Log Inventory (last known status, Jul 29)

| Log file | Model | Status | Size | Cache verified |
|---|---|---|---|---|
| `qwen3next_fp8_download.log` | Qwen3-Next-80B-A3B-Instruct-FP8 | ✅ Complete (18/18, 11m46s) | 82 GB | ✅ Yes |
| `llama33_download2.log` | Llama 3.3-70B-Instruct | ✅ Complete (53/53, 35m) | 282 GB | ✅ Yes |
| `llama33_download.log` | Llama 3.3-70B-Instruct | ⏳ Partial (1/53, then stopped) | — | ❓ Unknown |
| `llama_download.log` | Llama 3.1-70B-Instruct | ❌ Failed — GatedRepoError 403 | — | ❌ No |
| `hermes_download.log` | Nous Hermes 4.3-36B | ⏳ Partial (3/22, then stopped) | — | ❓ Unknown |
| `setup_mellum2.log` | Mellum2-12B-A2.5B | ⚠️ Downloaded (fallback succeeded), serve failed | 23 GB | ✅ Yes |

When checking download status, scan ALL files in `/home/thefox/*.log` sorted by mtime — partial downloads (interrupted mid-way, e.g. `1/53` or `3/22`) are common and look like they failed but may have partial cache. Always distinguish:
- **Complete**: all files fetched, success marker present
- **Partial**: interrupted mid-download, may have some cached blobs
- **Failed**: clear error (403, network, auth)
- **Not-started**: file exists but contains only a header, no progress

## Reference Files

- `references/post-reboot-brain-health.md` — post-reboot probe order, pass criteria, Qwen thinking trap, split-command agent pattern, load timing
- `references/engine-swap-and-health-probes.md` — engine-version swap checklist (branch→image→restart→verify), healthy-endpoint contract per engine, thinking-budget probe bodies
- `references/llama-33-false-positive.md` — Llama 3.3 download log-claim vs cache-mismatch
- `references/qwen3-next-fp8-verification-pattern.md` — Full verification sequence, completion markers table, all log file statuses
- `references/gb10-display-failure.md` — GB10 Grace Blackwell display server / GDM GUI failure (blank monitor, X server init loop)
- `references/two-spark-cluster-staging.md` — TP2 pair staging: file inventory, NFS-export vs local-copy staging, refunnel + preflight traps
- `scripts/verify-spark-health.sh` — Standalone script to verify full stack health (API + model + inference); note it was written for the vLLM era (Bearer key, :8002) — re-derive port/model/paths live before running it on the TensorFold engine
