# Concurrency, queueing, and the shared KV pool (TensorFold on Spark)

Use when a dashboard or `/health` shows requests queued while lanes sit idle, when the user
quotes a stream count and asks whether the live build matches it, or when a turn that should
take seconds takes many minutes.

## Probe order

1. **Lanes and window actually configured** — env and args, not memory:

```bash
ssh spark 'docker inspect <container> --format "{{range .Config.Env}}{{println .}}{{end}}" | grep TF_DS'
ssh spark 'docker exec <container> sh -c "ps -eo args" | grep -m1 tensorfold-native | tr " " "\n" | grep -A1 -E "^--(parallel|context|pool)$"'
```

2. **Configured window vs recipe capability** — four sources, and the override wins:

| source | what it proves |
|---|---|
| `curl -s :8888/v1/models` → `max_model_len` | what clients are actually told (Hermes sizes its own prompts from this) |
| `ps -eo args` in the container | the live `--context` / `--pool` |
| recipe `scripts/config.sh` | the default (`CONTEXT="${CONTEXT:-1048576}"`) |
| recipe `scripts/local.sh` | the user preset, sourced AFTER `config.sh`, so it silently wins |

A `local.sh` written while the head still ran a desktop survives the headless switch: the
window and the pool stay halved while the recipe default is unchanged. Never answer "this
build is N streams / N context" from the recipe or from memory — the override is the answer.

3. **Live state** — `/health` carries every number a dashboard needs:

| field | meaning |
|---|---|
| `max_batch_size` | lanes (streams) the engine runs at once |
| `live.connections` / `requestsRunning` | streams decoding now |
| `live.waiting` / `requestsWaiting` | requests admitted but not yet placed |
| `context_length` | per-request window (`CONTEXT`), not the pool |

4. **Who holds the pool** — per-stream occupancy and finished-request sizes:

```bash
curl -s http://<host>:8888/metrics | grep -E 'kv_cache_usage_ratio|preemptions_total'
ssh spark 'docker logs --tail 40 <container> | grep done'   # done chatcmpl-… prompt=61001 cached=59392 …
```

## Admission semantics (the part that reads as a bug)

- `PARALLEL` streams share one pool of positions. With `POOL` empty the pool equals
  `CONTEXT`, so PARALLEL streams at the full window take turns — `scripts/config.sh`
  states this next to `PARALLEL`.
- **A request reserves its prompt AND its reply budget:** `prompt + max_tokens +
  ROUND_ROWS + 2` positions, aligned to 2,048 (18 extra at the default 16-row rounds).
  A request naming no budget is charged `MAX_TOKENS`. Prompt and budget together above the
  pool is refused (`PromptTooLong`), not queued.
- Consequence: the pool's usable context per stream is `POOL / PARALLEL − max_tokens − 18`,
  not `POOL / PARALLEL`. At `POOL=2097152`, four streams with a 131,072-token budget fit
  ~393,000 tokens of context each; with `MAX_TOKENS=32768` the same pool fits ~491,000.
- Kept prompt states hold their extent in the same pool, so several long conversations
  resident leave less room than the sum suggests; the docs warn that "several histories
  compete for the same positions" and that lowering `CONTEXT` can evict conversations that
  each fit individually.
- Worked example of a queue with free lanes: pool 524,288, four lanes, two sessions carrying
  250k-token prompts and a 32k budget each reserve ~283k apiece — 566k total. The second
  waits, though two lanes are idle. Nothing is broken; the pool is full.

## Sizing and levers

Ranked by what actually moves wall-clock time:

| lever | effect | cost |
|---|---|---|
| Fewer concurrent sessions | sessions of 100–280k tokens each hold a large share of the pool; 2–3 fit where 5 cannot | free; total work is unchanged, and on a 4-lane box sequential beats parallel |
| Smaller contexts (compaction, trimmed tool output) | positions per stream drop proportionally | free |
| `POOL=<positions>` | raises the shared pool above `CONTEXT` (patch 0008); measured example admits four concurrent ~500k-token prompts at `POOL=2097152` | ~0.9 GiB host memory per 1M positions per rank |
| `KV_SHARD=1` | same `POOL` split one part per Spark, each node keeps only its compressed KV (measured 1,062 vs 1,783 MiB/rank at 2.1M positions) | 1–4% slower decode; with `POOL` empty the sharded pool derives from `CONTEXT` (2,101,248 at a 1M window) |
| `PARALLEL` 4 → 5/6 | extra lanes | only helps once the pool is raised; aggregate throughput is roughly fixed (~110 tok/s at 3–4 streams), so per-stream rate falls |
| Lower `MAX_TOKENS` / cap `THINKING_BUDGET` | shrinks every admission reservation and bounds lane hold time | shorter replies or reasoning |
| Auxiliary calls off this endpoint | title/compression/vision requests stop competing for the same pool | free |

Before proposing a raise, read the head's headroom (`free -g`, memguard.log). A desktop
session on the head consumes a GiB or two of the same budget and the docs' worst-case dip
lands under memguard's 2.5 GiB floor. `MIN_AVAIL_GIB` (112) makes `start.sh` refuse a launch
unless the pair is stopped first, so a `POOL` change is always stop-then-start with a model
reload — say that plainly rather than presenting it as a config edit.

## Measuring the wait (do this before answering "why so slow")

A 20–30 minute turn is almost never one slow call; it is a queue sampled many times.

```bash
python3 ~/.hermes/skills/mlops/dgx-spark-vllm-deploy/scripts/agent_latency_report.py --hours 2
```

It parses `~/.hermes/logs/agent.log` lines of the form
`API call #n: model=… provider=… in=<tok> out=<tok> total=… latency=<s> cache=<hit>/<in>`
and reports count, median, p90, max, total model-minutes, per-session totals, and the
slowest calls with their input sizes. Cross-check one or two calls against
`docker logs -t <container>` (POST timestamp → `done chatcmpl-…`) to separate queue wait
from decode: a 778 s call emitting 2,515 tokens is ~690 s of waiting, not generation.

Read the distribution, not one number: median 21 s with p90 315 s means the box is fine
until several long sessions overlap. Report the input sizes of the slow calls — that is the
actual finding, and it points straight at the context/compaction lever.

## Traps

- `docker ps` truncates command args — `--parallel` / `--context` values are only readable
  via `docker exec … ps -eo args`.
- The run's own log may not be the newest file in `LOG_DIR` (`~/.cache/dsv41-tensorfold/logs`
  holds gzipped per-start logs); the live container's stream is in `docker logs`. Do not
  conclude "no queue messages" from an old gz file.
- The engine does not log admission decisions; absence of "waiting" strings is not evidence
  that nothing queued. Use `/health` + `/metrics`, and sample twice a few seconds apart to
  show the queue draining instead of asserting it will.
- Bench files (`--streams 1,2,4`) and port-experiment docs (8 streams under KV sharding) are
  different configurations from the live pair. Quote the live env when correcting a
  stream-count assumption.
- `nvidia-smi` memory columns read `[N/A]` on GB10 unified memory; the pool lives in host
  RAM, so `free -m` / `MemAvailable` is the number that matters, not VRAM.
