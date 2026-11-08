---
name: dgx-spark-vllm-deploy
description: Deploy vLLM on NVIDIA DGX Spark (GB10, 128GB unified memory) as an OpenAI-compatible inference server for Hermes Agent. Covers initial setup, API key security, boot persistence, health monitoring, and concurrency tuning.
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
- DGX Spark reachable at LAN IP (e.g., `$SPARK_HOST`)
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
Read `references/cluster-2node.md` before any 2+ node cluster setup, unattended long transfer, no-sudo TP=2 launch, or live-model swap. It covers: direct-DAC topology and setup-cluster.sh requirements, the port/RAM collision gate (staging-only vs launch = user GO), chain-relaunch keeper crons (window cap must exceed one-file transfer time; refunnel-loop detection via duplicate `.incomplete` hash prefixes), worker-via-cable probing, disk-full/wedged-transfer triage (free-space budget before relaunch; open-handle + recipe-input scan before pruning; bulk deletes need explicit user approval first), the host-path (no-root) launch mode for recipes that want an NFS export, the swap pre-flight/rollback checklist, benchmarking a pair against the recipe's own numbers, and auditing a live pair against its recipe's defaults.

Standing rules for a TP=2 pair:
- **The head node must be headless** (`systemctl get-default` = `multi-user.target`). A desktop session there collapses prefill (measured 806 -> 2116 tok/s at 8K after going headless) while leaving single-stream decode almost unchanged — a healthy decode number does not clear the head. Check `free -g` and the recipe's memguard floor before blaming the engine or the launch mode.
- **A reboot leaves the pair down** unless the recipe's systemd units are installed; run `start.sh` on the head, confirm `docker ps` on both nodes, then the recipe's smoke test + `/v1/models` before calling it live.
- **Benchmark with the recipe's own tool against its own published table**, on the head over loopback. Numbers from a different tool (prose dashboard vs random-word bench) are not comparable.
- **Updating the pair means pulling the recipe and rebuilding the image, not editing the checkout.** Engine-patch commits change the image hash and require a rebuild with the pair stopped; a prebuilt image may not exist for the new hash (`manifest unknown`) — build locally from the image stage only. Run the whole stop -> build -> copy -> start chain as one backgrounded script with an exit marker. Procedure and the rollback record are in `references/cluster-2node.md`.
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

## Security Notes
- NEVER paste API keys in chat or session history
- `--api-key` passes key via file, not command line (avoids ps/proc exposure)
- LAN-only first; add Tailscale or reverse-proxy auth later