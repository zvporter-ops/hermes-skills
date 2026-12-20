# hermes-skills

A curated set of 40 skills for [Hermes Agent](https://github.com/NousResearch/hermes-agent) — the procedural
knowledge that makes an agent behave predictably on long, messy, real work. Mostly Markdown, plus a few
zero-dependency Python helper scripts, portable to any agent that reads a skill file.

Each skill is a directory with a `SKILL.md` (frontmatter + procedure) and optional `references/`, `scripts/`,
or `templates/`.

## What's in here

| Area | Skills |
|---|---|
| **Long-run execution** | `durable-agent-state`, `universal-loop`, `overnight-unattended-runs`, `evidence-first-agent-execution`, `evidence-first-execution`, `semi-autonomous-research` |
| **Reliability** | `reliable-cron-jobs`, `cron-automation`, `macos-service-supervision`, `browser-session-reuse`, `context-compression-mitigation` |
| **Verification** | `self-verification-hygiene`, `source-emission-integrity`, `pre-commit-quality-gate`, `systematic-discovery` |
| **Answering under uncertainty** | `confidence-gated-pipeline` |
| **Local models / Spark** | `dgx-spark-vllm-deploy`, `spark-multi-model-bench`, `spark-vllm-reasoning-effort-wiring`, `spark-model-operations` |
| **Hermes itself** | `hermes-maintenance`, `hermes-projects`, `hermes-skills`, `installing-third-party-agent-skills`, `skill-forge` |
| **Repo hygiene** | `repo-hygiene-agents-md`, `agent-engineering` |
| **Knowledge bases** | `wiki-auto-ingest`, `wiki-maintenance-tools`, `vault-source-automation`, `karpathy-llm-wiki`, `knowledge-to-book`, `source-synthesis` |
| **Agent scaffolding** | `pre-build-discipline`, `pi-agent-harness`, `master-task-list`, `task-auto-add`, `memory-ruleset`, `work-pack-planner` |
| **OSINT / investigations** | `osint-investigation` |

## The ones worth reading first

- **`durable-agent-state`** — the 262k context window is RAM; the filesystem is disk. A `state.json` +
  `plan.md` + append-only `log.md` protocol that survives compaction, attention decay, and session handoff.
  Includes the atomic-write and single-writer-lock patterns.
- **`evidence-first-agent-execution`** — why an agent that says "done" without a path, exit code, or output
  sample in the same message has not done anything. Also covers the repair paradox: a broken primary model
  cannot be used to fix itself.
- **`confidence-gated-pipeline`** — separate evaluation from generation. The model rates whether it has enough
  context, names what is missing, and only then answers.
- **`self-verification-hygiene`** — when your verifier goes red, suspect the verifier first. The catalogue of
  instrument defects (wrong expected value from recall, fixture contradicting its own premise, substring
  matching instead of resolved paths, unsealed environment, harness plumbing that silently skips checks) is the
  most useful part.
- **`repo-hygiene-agents-md`** — recursive `AGENTS.md` trees plus a linter that exits **1** with imperative fix
  messages, because warnings do not change agent behavior and errors do.

## Install

Copy a skill directory into your Hermes skills folder:

```bash
cp -r skills/durable-agent-state ~/.hermes/skills/
```

Or the whole set:

```bash
cp -r skills/* ~/.hermes/skills/
```

Skills load by name (`skill_view("durable-agent-state")`). Category subdirectories are optional — Hermes reads
`SKILL.md` anywhere under the skills root.

## Adapting them

These were written against one machine, so a few conventions appear that you will want to change:

| Placeholder | Meaning |
|---|---|
| `$VAULT_ROOT` | the root of a markdown knowledge base |
| `$SPARK_HOST`, `$SPARK_USER` | a remote GPU host |
| `$TELEGRAM_CHAT_ID` | an alert destination |

Paths and hosts have been replaced with these placeholders. Where a skill references a specific corpus, tool, or
person, that reference has been generalized or removed — the procedure is what transfers, not the example.

## What is deliberately not here

Third-party skills installed from the community are **not** redistributed in this repo: the holographic memory
provider, progressive-skill, tool-slimmer, ponytail, superpowers, and the Home Assistant plugin are other
people's work and belong in their own repositories. See `ATTRIBUTION.md`.

## Validate

```bash
python3 scripts/check_skills.py     # every skill must have a name, description, and a real body
```

CI runs the same check on every push (`.github/workflows/ci.yml`). It caught a skill whose frontmatter was
never closed — the entire file was YAML, so the body was empty and the skill would load with no procedure.

## Related

- [`hermes-ops`](https://github.com/zvporter-ops/hermes-ops) — dependency-free scripts that several of these skills
  describe
- [`transcript-forge`](https://github.com/zvporter-ops/transcript-forge) — the pipeline behind
  `transcript-analysis-pipeline`
- [`cgp`](https://github.com/zvporter-ops/cgp) — the implementation behind `confidence-gated-pipeline`

## License

MIT for the skill text in this repository. See `LICENSE`.
