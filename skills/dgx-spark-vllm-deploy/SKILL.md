---
name: dgx-spark-vllm-deploy
description: Deploy/operate Spark LLM serving, health, concurrency.
version: 1.0.0
platforms: [macos, linux]
metadata:
  hermes:
    tags: [dgx-spark, vllm, inference, local-llm, docker]
    category: mlops
---

# DGX Spark vLLM Deployment

Deploy vLLM on NVIDIA DGX Spark (GB10, 128GB unified memory) as an OpenAI-compatible inference server for Hermes Agent.

## Trigger Condition
User says "set up spark", "spark vllm", "deploy dgx", or "spark inference".

## Prerequisites
- DGX Spark reachable at LAN IP (e.g., `100.106.18.71`)
- SSH configured: `ssh spark` → user@IP
- Docker installed on Spark
- NVIDIA container toolkit installed

## Steps

### 1. Verify Reachability
```bash
ping -c 1 -W 1000 <spark-ip>
nc -z -G 2 <spark-ip> 22
```
If reachability is only via Tailscale, check `tailscale status`/netcheck first: a relay-stuck state (PortMapping empty) makes home-LAN paths time out with errno 60 and Hermes silently falls back to the cloud fallback model (the amber "model changed" banner is the only hint). A "down" reading may be transport, not server — fix the relay path (UPnP or UDP 41641/41642 direct to Spark) before trusting LAN-path probes.

Probes run from the Mac must carry their own timeout: macOS ships no `timeout` binary, so `timeout 25 ssh ...` dies with `command not found` — which reads exactly like an unreachable host and sends you debugging the wrong layer. Use `ssh -o ConnectTimeout=10`, `curl -m N`, `ping -c 1 -W 1000`.

### 1b. Probe capacity before planning a second model
`nvidia-smi --query-gpu=name,memory.total,memory.used --format=csv,noheader` reports `[N/A]` for memory on GB10 — unified memory is not a discrete VRAM pool, so that column proves nothing. Read `free -g` instead. A resident model routinely holds most of the 121 GB (a large MoE leaves ~6 GB available), which means adding a second model, serving a VLM for vision work, or starting a LoRA-training job is a **swap**, not a co-residency. Check what is actually served before assuming a port is free:
```bash
ssh spark 'free -g | head -2; curl -s --max-time 4 http://localhost:8888/v1/models; df -h / | tail -1'
```

### 2. Pull vLLM Docker Image on Spark
```bash
ssh spark 'docker pull vllm/vllm-openai:cu130-nightly'
```

### 3. Create Run Script on Spark
Create `~/spark-vllm/run-vllm.sh` on Spark:
- NVIDIA runtime (`--runtime nvidia`)
- `--gpu-memory-utilization 0.85` (conservative for unified memory)
- `--max-num-seqs 128` (single-user, small-batch)
- `--max-model-len 131072`
- Model: `Qwen/Qwen3.6-35B-A3B-FP8`
- `--chat-template-kwargs '{"enable_thinking": false}'`
- Mount HF cache: `-v ~/.cache/huggingface:/root/.cache/huggingface`
- Include docker/nvidia readiness wait loop with retries
- Log to `~/spark-vllm/run.log`

### 4. Start Container
```bash
ssh spark 'bash ~/spark-vllm/run-vllm.sh'
```

### 5. Verify Health from Mac
Probe with a **minimal chat-completion request against the port actually fronting inference** (8888 when an nginx front proxy fronts the engine; 8000 only when vLLM is exposed directly and may legitimately answer 000/404/405 while healthy). `/health` and `/v1/models` behind the front proxy answer 404/405/000 on a WORKING server — never conclude "down" from those codes; a chat request that completes is the only healthy verdict.
```bash
curl -sS -m 5 http://<spark-ip>:8888/v1/chat/completions -H "content-type: application/json" -d '{"model":"<served-model>","messages":[{"role":"user","content":"ping"}],"max_tokens":4}'
```
Expected: HTTP 200 + completion body.

### 6. Configure Hermes on Mac
```bash
hermes config set model.provider custom:spark
hermes config set model.base_url http://<spark-ip>:8000/v1
hermes config set model.model Qwen/Qwen3.6-35B-A3B-FP8
hermes config set model.max_tokens 8192
hermes config set model.key_env SPARK_VLLM_API_KEY
```

### 7. Set Fallback Provider
```bash
hermes config set fallback_providers.0.provider nous
hermes config set fallback_providers.0.model x-ai/grok-4.5
```

### 8. Configure API Key Security
**On Spark:**
```bash
mkdir -p ~/.config/vllm && chmod 700 ~/.config/vllm
# Generate key, write to ~/.config/vllm/api_key (mode 600)
chmod 600 ~/.config/vllm/api_key
```

**On Mac:**
```bash
echo "SPARK_VLLM_API_KEY=<key>" >> ~/.hermes/.env
```

**On Spark**, redeploy container with `--api-key`.

### 9. Boot Persistence on Spark
Add to crontab (`crontab -e`):
```
@reboot sleep 30 && bash /home/<user>/spark-vllm/run-vllm.sh
```
Also set docker container restart policy: `unless-stopped`.

### 10. Deploy Health Watch on Mac
Deploy `~/.hermes/scripts/spark-vllm-health.sh` (reads `SPARK_VLLM_API_KEY` from `.env`, curls `/v1/models`, silent when healthy, alerts on DOWN/RECOVERED).

Create cron job: every 5 min, `no_agent=true`, deliver Telegram.
- Keep silent-healthy ticks cheap: verify suppression via `~/.hermes/cron/deliveries.db` (deliveries table) after a forced test tick — `executions.db` "succeeded" only proves the script ran, not that Telegram stayed quiet; 96 fires × non-suppressed output = 96 spam messages.

## Multi-Spark / unattended transfers
Read `references/cluster-2node.md` before any 2+ node cluster setup, unattended long transfer, no-sudo TP=2 launch, or live-model swap. It covers: direct-DAC topology and setup-cluster.sh requirements, the port/RAM collision gate (staging-only vs launch = user GO), chain-relaunch keeper crons (window cap must exceed one-file transfer time; refunnel-loop detection via duplicate `.incomplete` hash prefixes), worker-via-cable probing, staging weights while a pair is live (head-only downloads, COMPLETE-marker gating, hub/blobs progress measurement), disk-full/wedged-transfer triage (free-space budget before relaunch; open-handle + recipe-input scan before pruning; bulk deletes need explicit user approval first), the host-path (no-root) launch mode for recipes that want an NFS export, the swap pre-flight/rollback checklist, benchmarking a pair against the recipe's own numbers, auditing a live pair against its recipe's defaults, and cache cleanup of idle/duplicate weights (live inputs resolved from the container's ENV and the recipe's `prepare.sh`; duplicate builds told apart by the launcher's `STOCK_MODEL_ID`; paused downloaders killed, not left paused).

**Before deleting anything from a Spark's HF cache**, prove which repos are live inputs: `docker inspect <container> --format '{{range .Config.Env}}{{println .}}{{end}}'` (Binds only show the cache root, not the per-repo paths) plus the recipe's `prepare.sh` input lines. A repo id that is not the served model can still be load-bearing (Engram/table source), and two repo ids can be the same model in different quant builds — the one the supervisor's `start.sh` names is the keeper. Deleting a `models--*` dir also does NOT free bytes that live in the shared pool `hub/blobs` (snapshots can link `../../../blobs/...`), so re-measure the cache root after every delete and run the orphan scan before reporting space reclaimed. Detail: `references/cluster-2node.md`, "Pruning idle / duplicate weights".

Standing rules for a TP=2 pair:
- **The head node must be headless** (`systemctl get-default` = `multi-user.target`). A desktop session there collapses prefill (measured 806 -> 2116 tok/s at 8K after going headless) while leaving single-stream decode almost unchanged — a healthy decode number does not clear the head. Check `free -g` and the recipe's memguard floor before blaming the engine or the launch mode.
- **A reboot leaves the pair down** unless the recipe's systemd units are installed; run `start.sh` on the head, confirm `docker ps` on both nodes, then the recipe's smoke test + `/v1/models` before calling it live.
- **Benchmark with the recipe's own tool against its own published table**, on the head over loopback. Numbers from a different tool (prose dashboard vs random-word bench) are not comparable.
- **Updating the pair means pulling the recipe and rebuilding the image, not editing the checkout.** Engine-patch commits change the image hash and require a rebuild with the pair stopped; a prebuilt image may not exist for the new hash (`manifest unknown`) — build locally from the image stage only. Run the whole stop -> build -> copy -> start chain as one backgrounded script with an exit marker. Procedure and the rollback record are in `references/cluster-2node.md`.
- **A pair crash can strand the unit in `failed`.** After a rank-pair break (exit 75), auto-restarts can fail start.sh's memory gate (`only N GiB available on <worker>, 112 GiB needed`) before the worker's memory frees, and then systemd hits start-limit. Check `free -g` on both nodes, then `systemctl --user reset-failed dsv41-tensorfold && systemctl --user start dsv41-tensorfold`, and confirm with a chat request. Do not set MIN_AVAIL_GIB=0.
- **One ping right after a restart proves nothing.** Memguard (`~/.cache/dsv41-tensorfold/logs/memguard.log`) kills the container about 30 s after load if MemAvailable stays under 2.5 GiB. Bulk `hf download` on EITHER node fills the page cache and causes this. Before restart: `pgrep -af 'hf download'` on both nodes, `kill -STOP` the wrapper scripts and kill the `hf` children. After restart: send chat requests for 3+ minutes, and read memguard.log and `NRestarts` before you report it is live. If `reset-failed` + `start` still fails the same gate, find what is holding RAM on the worker (a running downloader, a stray container, page cache from bulk I/O) and stop THAT — the gate is reporting a real resident consumer, and clearing it by lowering the floor is how a pair gets launched into an OOM.
- **Never stage weights on the worker while the pair is live.** A bulk `hf download` on rank 1 fills page cache on a 121 GiB unified-memory node and pushes MemAvailable under the 112 GiB gate, so the pair breaks (rank 1 dies, rank 0 logs exit 75) and every auto-restart then fails its own memory gate while the downloader runs. Bulk pulls go on the HEAD only; the worker receives weights by cable copy with the pair stopped. A download request is a CACHE request — never restart, swap, or repoint inference as part of it, and when the live model does go down, say plainly what died and when, not what you intended.
- **Boot persistence is the recipe's systemd USER unit** (`FOREGROUND=1 PREPARE=0`, absolute `WorkingDirectory`, `Linger=yes`), and the hand-run stack must be stopped before `enable --now` — otherwise the unit sits "active" with a dead server behind it. See the same reference.

## Swapping the live local model (pre-flight)
A swap is a stop-then-start on the SAME port, so anything that auto-restarts the old server will collide with the new one. Before stopping it:
- List relaunchers: `systemctl --user list-units --all | grep -i <model>`, their `.timer`s, `crontab -l`, and `docker inspect -f '{{.HostConfig.RestartPolicy.Name}}' <old-container>`. Stop the old model's supervisor and its maintenance/heartbeat timers first; re-enable only on rollback.
- Write `~/<name>-rollback.sh` on the head node and `bash -n` it before the swap (stop new stack → `docker start` old container → re-enable units → print the Mac config-restore command). No rollback file = one-way door.
- Probe the new server's `reasoning_effort` values (`xhigh`/`high`/`medium`) with curl before repointing Hermes — a 400 on effort triggers the cloud fallback and masquerades as a bad local model.
- Repoint config in one validated YAML pass covering `model.default`, every `auxiliary.*` block, and each provider's `models:` map — a `hermes config set` loop leaves the aux blocks (compression, triage, curator) on the stale id. Back up `config.yaml` with a swap-identifying name first.
- Finish with a `hermes chat -q` round trip and confirm the Mac's source IP in the server log; then tell the user to run `hermes gateway restart` themselves — the gateway blocks self-restart from inside a session.

## Key Files
- Spark run script: `~/spark-vllm/run-vllm.sh`
- Spark logs: `ssh spark 'docker logs -f vllm-spark'`
- Mac health script: `~/.hermes/scripts/spark-vllm-health.sh`
- Mac config backup: `~/.hermes/config.yaml.bak.*`
- API key on Spark: `~/.config/vllm/api_key` (mode 600)
- API key on Mac: `~/.hermes/.env` line `SPARK_VLLM_API_KEY=`

## Concurrency Tuning
```
--gpu-memory-utilization 0.85  (was 0.80)
--max-num-seqs 128             (was 4)
Available KV cache: ~62 GiB
Max concurrency at 131k tokens/request: ~23.5
```

## Reading live concurrency: streams, slots, and the shared pool

When the user asks "why is it queued", "how many streams is this build?", or reads a dashboard number aloud, answer from the live container — never from a remembered figure (handbook rows, bench summaries, and port-experiment docs describe other configs):

```bash
ssh spark 'docker inspect <container> --format "{{range .Config.Env}}{{println .}}{{end}}" | grep TF_DS'
ssh spark 'docker exec <container> sh -c "ps -eo args" | grep -m1 tensorfold-native | tr " " "\n" | grep -A1 -E "^--(parallel|context|pool)$"'
ssh spark 'curl -s --max-time 6 http://localhost:8888/health'   # max_batch_size, live.connections, live.waiting
```

Rules:
- **Lane count is `--parallel` / `TF_DS_STREAMS`, and the recipe default is 4.** `docker ps` truncates the args, so read them through `docker exec … ps -eo args`; grep with `-A1` because the value sits on the line after `tr`. Eight-stream numbers belong to the KV-shard/spill port experiments or a handbook comparison row — the recipe's benches run `--streams 1,2,4`. Name the config a number came from before comparing it.
- **`requests_waiting > 0` with idle lanes is normal, not a fault.** Admission is KV-position-bound, not lane-bound: with `POOL` unset the pool is `CONTEXT` positions shared by every stream and by kept prompt states, so PARALLEL streams at the full window take turns. Free lane ≠ free positions. A queued request drains as earlier turns finish; a flat `preemptions_total` is the sign it is waiting, not thrashing.
- **Measure the occupier before proposing a fix.** `curl -s http://<host>:8888/metrics | grep kv_cache_usage_ratio` gives each stream's share of its window; `docker logs --tail 40 <container> | grep done` prints `prompt=<n> cached=<n>` per finished request — the only per-request size evidence the engine emits. Agent turns routinely carry 60k+ prompts, so three or four of them plus kept states exhaust a halved pool.
- **The tuning lever is `POOL`, not `PARALLEL`.** Raising `PARALLEL` past what the pool holds only deepens the queue. `POOL` costs ~0.9 GiB host memory per 1M positions per rank, and with a desktop session on the head the docs' worst-case dip lands under memguard's floor — offer it as a measured trade-off, never as the default fix. `KV_SHARD=1` buys back roughly half that memory for 1–4% decode, which is the pair to propose when the head is tight.
- **Admission reserves the reply budget, not just the prompt.** The reservation is `prompt + max_tokens + ROUND_ROWS + 2`, aligned to 2,048, and a request that exceeds the pool is refused (`PromptTooLong`) rather than queued. So a 250k prompt under a 32k `MAX_TOKENS` holds ~283k positions and two such sessions cannot coexist in a 524,288 pool — the second waits with lanes free. When the user reports long waits, lower `MAX_TOKENS` (or cap `THINKING_BUDGET`) before raising `PARALLEL`; it shrinks every reservation.
- **Read the configured window from four sources before blaming the hardware.** Live `/v1/models` → `max_model_len`; `docker exec … ps -eo args` → `--context`/`--pool`; recipe `scripts/config.sh` → the default (`CONTEXT="${CONTEXT:-1048576}"`); and `scripts/local.sh` → the override, which is sourced after `config.sh` and wins. A `local.sh` preset written for a head that still ran a desktop persists across the headless switch and silently halves both the window and the pool, so "we have 1M" can be true of the recipe and false of the live build. Quote all four before answering a context-window question.
- **Auxiliary model calls compete for the same pool.** Title generation, compression, and vision calls hit the same endpoint and carry short timeouts (30 s by default), so during saturation they time out, retry, and consume queue slots — visible in `~/.hermes/logs/agent.log` as `request to http://<spark>:8888/v1/ timed out after 30.0s`. Move auxiliary blocks to a different provider or disable them when diagnosing a slow turn, and say so instead of attributing the delay to the main model.
- **Attribute the wait with numbers, not theory.** Hermes logs every call as `API call #n: … in=<tokens> out=<tokens> latency=<s> cache=<hit>/<in>`, and `docker logs -t` prints a POST and its `done chatcmpl-…` pair, so request-to-completion is measurable per call. Aggregate before answering: median and p90 latency, and the input sizes of the slowest calls, separate queue wait from decode.
- **Dashboard chips report capacity, not availability.** sparkDash renders `<running> running · <waiting> queued · <parallel> slots` (`src/components/OverviewPage/SparkCard.tsx`); the third number is `slotsTotal`. Read a "4" as "4 lanes exist", never "4 free" — correct the misread before explaining the queue, or the user keeps hunting a phantom bug.

Probe order, field names, reservation math, and pool sizing: `references/concurrency-and-queueing.md`. Per-call wait vs decode from Hermes' own log: `python3 ~/.hermes/skills/mlops/dgx-spark-vllm-deploy/scripts/agent_latency_report.py --hours 2`.

## Security Notes
- NEVER paste API keys in chat or session history
- `--api-key` passes key via file, not command line (avoids ps/proc exposure)
- LAN-only first; add Tailscale or reverse-proxy auth later