---
name: spark-vllm-reasoning-effort-wiring
description: "Use when a vLLM route 400s, falls back silently, or dies at provider auth in Hermes."
version: 1.0.0
tags: [hermes, vllm, reasoning-effort, fallback, dgx-spark]
platforms: [macos, linux]
---

# vLLM reasoning_effort Wiring (Hermes custom:<route>)

Symptom: the session silently leaves the local model. Gateway log shows
`Model fallback: <model> via custom:<route> unavailable (request format rejected); using <cloud> via nous`
in the first turns and never a `Primary model restored` line.

## Step 1 — Probe the server's REAL accepted set (never trust the pydantic literal list)

vLLM-style servers validate `reasoning_effort` in TWO layers; the second is the truth:
- layer 1 (pydantic literal): unknown names only — 400 with `'param': 'body.reasoning_effort'`
- layer 2 (model server): the model's own set — 400 with
  `Unexpected reasoning effort <x>. Supported types are <A>, <B>, and <C>`

Probe every ladder level (None, none, minimal, low, medium, high, xhigh, max, ultra), each twice
(with and without `tools`). Send clean JSON — a `json_invalid` 400 from your own shell quoting reads
exactly like a server rejection. The pydantic literal list is WIDER than the model's real set, so
using it as the fix fails silently (Qwen3.8-Flash-Next: literal allows
none/minimal/low/medium/high/xhigh/max; the server runs only **none/low/medium/xhigh**).

## Step 2 — Pin the effort per model (config-side, works today)

`agent.reasoning_overrides.<bare-model-slug>` beats global `agent.reasoning_effort` on every resolve
surface (CLI, gateway, TUI, cron, `switch_model`, fallback activation — all go through
`resolve_reasoning_config`). Use the BARE slug (exact match wins).

```yaml
agent:
  reasoning_overrides:
    qwen3.8-flash-next: medium
```

Agents cannot edit `config.yaml` directly — change it through the CLI: `hermes config set
agent.reasoning_overrides.<slug> <effort>` and `hermes config get agent.reasoning_overrides` to
verify. Note `hermes config set` splits keys on dots — pass a key that has NO dots in it, or set the
whole dict as one inline-YAML value.

Keep `model.reasoning` and the pin in agreement — a stale `model.reasoning` that nothing wins on
still misleads every later reader into thinking it ships. `model.reasoning` coexisting with a pin
is the normal drift shape; fix by editing both through the CLI, not by trusting the display.

Where the knob actually lives: the per-request `reasoning_effort` the client sends (Hermes sends it
from `reasoning_overrides`/global), NOT the served default in the server start script. The server
`THINKING=1`/`REASONING_EFFORT` env only sets the endpoint's default for requests that omit the
field. Most authors' default is `high` (~0.9 numeric): Inkling's card, Mia/TensorFold and Sero's
EXL3 templates all ship `high = 0.9`; both builds show thinking cannot be switched off
(`reasoning_optional: false`), and `none` still reasons at 0.0.

Assess "optimal?" against: (a) pin present for the active model, (b) `model.reasoning` agrees, (c)
cap at 16384 both places, (d) pin matches the author's intended default unless the user chose
lower deliberately. `model.reasoning: xhigh` + global `medium` + no pin is drift, not a decision.

## Step 3 — Make the fallback non-sticky (check, don't assume)

- Fallback is **turn-scoped by design**: `restore_primary_runtime` runs at every turn start and
  flips `_fallback_activated` back to False. Stickiness comes only from the rate-limit cooldown
  (`_rate_limited_until`, 60s→…→4h, armed only for rate-limit reasons), entitlement rejection, or
  `_reasoning_effort_rejected`.
- A `format_error` (generic 400) DOES walk the chain (`should_fallback` set) — so the primary must
  stop 400ing, or recovery repeats uselessly every turn.
- Recovery rung `is_reasoning_field_rejection` matches only: structured `'param':
  'reasoning[_._]effort'` / `invalid_reasoning_effort`, OR the field token plus a generic
  UNSUPPORTED_PARAM_MARKERS / standalone "unsupported" within 32 chars. **"Unexpected reasoning
  effort … Supported types are …" matches NEITHER** — so an unsupported effort is NOT auto-dropped;
  it takes the fallback chain. Verify against the live body with
  `from agent.error_classifier import is_reasoning_field_rejection`.
- Per-route narrow vocab: `CustomProfile.supported_reasoning_efforts()` returns the widest
  `OPENAI_COMPAT_WIRE_EFFORTS` (deliberately — custom endpoints are undiscoverable). The narrow set
  is per-BASE_URL, not per-profile: add a base-URL-keyed set + `classify_api_error` hook in the
  profile (`build_api_kwargs_extras` is per-base-url capable) — it clamps proactively AND
  short-circuits recovery (the profile `classify_api_error` hook wins over message matching,
  error_classifier ~line 727).

- **`fallback_active` in `sessions.model_config.gateway_runtime` is a stale stamp, not a pin.** It records that the last turn ran on a fallback and stays `true` after the endpoint recovers, while the session's `model` column still shows the primary. Confirm whether a real pin exists by querying `gateway_routing` for that session key and reading `model_override` — absent or `None` means the next turn re-resolves to the primary and returns there as soon as the server answers. Report this distinction plainly: a sticky-looking banner is metadata, not a routing decision.
- **Connection-refused is a fallback cause with no config story.** A `curl` to the base_url returning `(7) Couldn't connect` / port closed means the local server died; Hermes falls back, and the user reads it as "it swapped my model". Verify the endpoint first (`/v1/models` 200 plus a chat smoke test) before auditing config, client overrides, or provider names — in this shape the config never changed at all.

## Step 4 — Resolution-death vs mid-turn failure (read state.db before theorizing)

Two distinct failure shapes that both surface as "wrong or dead model":
- **Mid-turn fallback**: the request WAS sent; logs show `Model fallback: ... via nous`. The
  fallback chain engages and can recover.
- **Resolution-death**: the turn dies BEFORE any API call — `Model resolution failed for session
  ...: provider 'custom' resolved without credentials` (AuthError code `missing_api_key`, surfaced
  as `auth_permanent`, `retryable:false`, reply ends "Your request was not processed").
  `_raise_for_credentialless_bare_custom` in `hermes_cli/runtime_provider.py` hard-rejects a bare
  `custom` request that carries no endpoint and no key, instead of the old silent fall-through —
  a `hermes update` that swaps the resolver can kill clients that still send the old loose shape.

Discriminate with a read-only state.db query: `sqlite3 "file:$HOME/.hermes/state.db?mode=ro"` and
check `session_model_usage`/`messages` for the failing session id — **0 rows = died at resolution
(provider-name problem, the endpoint is fine)**; rows present = requests really went out
(suspect endpoint, effort level, or output caps instead).

Provider NAME matters: bare `custom` ≠ `custom:spark`. A working session can display
"Provider: custom" as a post-expansion label while actually resolving through the named route —
compare resolved names, never display labels. Clients (e.g. the Desktop app's per-app/per-chat
model selector) send a provider+model override with EVERY request, overriding config.yaml; when
new chats die instantly while old sessions and cron keep working, suspect a client-side override
stuck on the bare name. Fix = make the client request the named route `custom:<name>` (must match
`custom_providers[].name` in config.yaml) or clear the override so it inherits the config default.
Do NOT paper over a client override by duplicating a `custom_providers` entry under the bare name.

## Traps

- `extra_body:` on a custom_providers entry is INERT against vLLM strictness — this build ignores
  unknown body keys (200, no effect). That inertness is Hermes-route + `extra_body`-nesting specific:
  hand-written DIRECT vLLM calls DO honor a TOP-LEVEL `chat_template_kwargs: {"enable_thinking": false}`
  (verified on the case-parity grading relay — thinking left on flooded/emptied `content` and retried
  empty; top-level placement + `max_tokens: 2000` gave clean verdict JSON in ~2s). Do not read this
  trap as "the flag does nothing anywhere" — it means only: don't rely on Hermes' `extra_body` to
  deliver it.
- `model.reasoning: none` coexists with `agent.reasoning_effort: medium` — the latter is what ships.
- Never send `ultra`: Hermes-internal Codex product tier; no wire accepts it (`clamp_effort` maps it
  to max on OpenAI-compat, which a vLLM model's server then 400s).
- Profiles are SEPARATE homes with their own `reasoning_effort` + `custom_providers`: ops/research/
  structure each had `xhigh` + a dead `:8002` base_url. Check each.
- Tiny `max_tokens` while thinking is on yields a reasoning-only stub (`finish_reason=length`,
  `content=null`, zero tool calls) — an expected outcome, not an `xhigh` bug. **Sep 30 2026
  recurrence proved the deeper chain**: with `max_tokens: 4096` the context compressor's own
  summary call (budget up to 10K output tokens, `_SUMMARY_TOKENS_CEILING=10_000`) ALSO dies
  truncated → compressor pauses further attempts → prompt blows past the 262144 window →
  HTTP 400 'shorten the prompt' on the primary AND on the Grok fallback (window-agnostic) →
  sticky model-changed banner with no `Primary model restored`. Keep
  `max_tokens`/`max_output_tokens` at 16384 in BOTH `model:` and the `custom_providers`
  entry; on truncation+400 pairs in errors.log, suspect the output cap before the effort level.
- `compression.model_thresholds` keys are substrings, longest wins. `hermes config set
  compression.model_thresholds.Qwen3.8-Flash-Next X` SPLITS ON DOTS and nests under key
  `Qwen3` → silently corrupts the dict into `{Qwen3: {8-Flash-Next: 0.85}}`. Set whole dicts
  as ONE inline-YAML value (`{Qwen: 0.28, Qwen3: 0.28}`) and re-read the parsed structure.
- Model-name casing matters: `model.default: qwen3.8-flash-next` vs server `/v1/models` id
  `Qwen3.8-Flash-Next` vs dead `Qwen/Qwen3.6-35B-A3B-FP8` (404 `does not exist` once Spark
  stops serving it — 404 is `not retryable`, kills the turn silently). Pin
  `reasoning_overrides` for BOTH spellings of the active model.
- Live-probe before trusting: POST /v1/chat/completions with both spellings, then grep logs
  post-restart for `400|404|does not exist|shorten the prompt` — must be empty.
- Never hand-type the served model name; probe `/v1/models` (needs the key) and copy the exact `id`.

## Verification

Run the ad-hoc harness `~/.hermes/cache/scratch/verify_fix.py` (exit 0, 23 checks) before trusting
any config change: it live-probes the accepted set, asserts the two-layer validator, asserts Hermes'
`is_reasoning_field_rejection` misses both real 400 copies, and checks `clamp_effort` monotonicity.
It is a probe, not a pytest suite — green = the plan's assertions are grounded, not suite-green.

1. `grep -iE 'Unexpected reasoning effort|unsupported.*reasoning|reasoning.*unsupported' ~/.hermes/logs/gateway.log`
   after restart → empty.
2. No `Model fallback:` lines for the primary; reasoning stays ON with the pin
   (`message.reasoning` non-null on a nontrivial prompt).
3. Fallback still REAL: point base_url at a dead port → a `Model fallback:` notice must appear;
   restore it → next turn returns (`Primary model restored`).
4. Subagents inherit the pin (`delegation.reasoning_effort: ''` = inherit parent, now = the pin).
