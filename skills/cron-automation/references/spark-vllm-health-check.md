# Spark vLLM Health Check — Debugging and Fixing

## Endpoint and port — never trust a hardcoded port

The Spark vLLM endpoint ($SPARK_HOST) MOVES ports between redeploys — historically :8002, later :8888. A health check pinned to a stale port is worse than no check: it either stalls its lane on connect timeouts or goes silently 'healthy' while the service is down. Rules:

- Before trusting or editing the check, get the LIVE endpoint from `~/.hermes/config.yaml` (`model.base_url`) or `hermes status`, and compare against the script's default. The script honors `SPARK_VLLM_BASE_URL` with an env-default; that default must be repointed in the script when the endpoint moves, not just overridden per-run.
- Sweep ALL carriers of the old port in one pass: `spark-vllm-health.sh`, `idle_work_queue.md` (the idle-work queue references the endpoint in its protocol), and any job prompt that names a model/endpoint. A queue file with a dead endpoint in its protocol stalls the agent that follows it (auxiliary-timeout chain).

## Verifying the health check (ad-hoc harness — run after ANY edit to it)

1. `bash -n ~/.hermes/scripts/spark-vllm-health.sh` (syntax gate).
2. Run against the LIVE endpoint → expect exit 0 and NO stdout (healthy is silent by design; that is also why silence alone is never proof of health).
3. Force DOWN: run once with `SPARK_VLLM_BASE_URL` pointed at a known-dead endpoint → must print `Spark vLLM DOWN … code=000` to stdout AND exit 0 without hanging. A check that prints nothing while down checks nothing — fix the check, not the alarm text.
4. Restore `~/.hermes/cache/spark-health/last_status` afterwards if the harness overwrote it (it holds ok/down state and gates alert-on-change).

## API-key / 401 path

The script reads `SPARK_VLLM_API_KEY` from `~/.hermes/.env` and sends it as a Bearer header (empty key → header omitted). On a 401 or on 'manual curl works but script fails': re-grep `.env` for the key line (a regenerated .env can drop or rename it), then test a manual `curl -sf <LIVE-endpoint-from-config>/v1/models` — check the PORT in that URL against the live endpoint first; a connect failure (curl exit 7) on a stale port means the endpoint moved, not that the service is down or the key rotated.

## Locations

- Script: `~/.hermes/scripts/spark-vllm-health.sh` (default endpoint via `SPARK_VLLM_BASE_URL`; keep the default equal to the served endpoint)
- State file: `~/.hermes/cache/spark-health/last_status` (ok/down; alert fires only on state CHANGE)
- Cron: `415729193798` (every 5 minutes, `no_agent=true`)

## Integration with System Health Check

`system-health-check.sh` also probes vLLM in its comprehensive sweep — when it reports vLLM DOWN, the dedicated 5-min watcher is the faster detection path, and the weekly sweep is the audit. Both must probe the SAME live endpoint; two files pinned to different ports means one of them is measuring nothing.
