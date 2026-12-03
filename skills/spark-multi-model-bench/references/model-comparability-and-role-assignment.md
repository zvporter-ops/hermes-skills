# Model comparability and role assignment

Use when asked "is model A comparable to model B" or "which of these two should drive the agent and which should be a helper". The deliverable is a same-scale comparison plus a concrete role recommendation, not two quoted index scores.

## Why the headline index misleads

- The AA Intelligence Index is reweighted between versions. Current v5.0 family: AA-Briefcase v1.1, AutomationBench-AA, Terminal-Bench 4.0, FrontierCode-AA 2.0, AA-Omniscience v1.1, GDP.pdf, HLE-Diamond, CritPt v2 (Hard Subset), Terminal-Bench-Science 0.1. A model that is strong on classic reasoning evals but weak on agentic tool use and factual restraint collapses here — one 276B model scores 40 on v4.1 and 13 on v5.0, against a class median of 23.
- Therefore: a score is only meaningful with its version stamp. v5.0 vs v5.0.1 differ mainly in a benchmark revision and are roughly comparable; v4.1 vs v5.0 are not.
- AA sometimes reports total params differently from the vendor (266B vs 276B on the same model). Treat total params as ±5%, and use **active params** for any serving or speed claim.
- AA's own per-model prose summary is worth quoting when it is blunt ("among the least intelligent models") — it is an independent read, not a vendor claim.

## Two benchmark clusters

| Cluster | Evals | Harness reality | What it rewards |
|---|---|---|---|
| Agent | DeepSWE v1.1, SWE-bench Pro, Vibe Code Bench | mini-swe-agent, OpenHands | Editing a real repo over many turns; recovering from own errors |
| Agent | BrowseComp, DeepSearchQA | with context compaction | Multi-hop search; deciding when to stop |
| Agent | MCP Atlas, Toolathlon | tool-calling | Right tool, correct schema, among many |
| Agent | Terminal-Bench 2.1 / 4.0 | CLI | Plain shell work |
| Agent | PMPP-Hard | long-budget harness | Grinding for hours without giving up |
| Agent | MRCR v2, GraphWalks, LongBench v2 | long context | Not losing the thread at 256K–512K |
| Knowledge-work | AA-Briefcase, GDPval-AA (Elo) | short-horizon artifact | Professional deliverable a human prefers |
| Knowledge-work | AutomationBench-AA, EnterpriseOps-Gym | business process | Multi-step business-workflow execution |
| Knowledge-work | AA-Omniscience | closed book | Facts held, and knowing what you don't know |

Same aggregate index, opposite shapes: two models can both read 20.1 while one wins code/search agents by large margins and the other wins artifact Elo and factual recall. Always show the split rather than one number.

**State where the split breaks down.** "Agentic" is not one thing: a model can win code and search agents while losing business-process agents (AutomationBench, EnterpriseOps-Gym) and plain CLI work. Say so explicitly instead of implying a clean binary.

## Role assignment

1. The Hermes primary both plans and executes. There is no separate orchestrator unless work is delegated — reject framings that assume a planner/executor split when the config has one model on the loop.
2. Default assignment: the model with agent-cluster wins drives the loop; the knowledge-cluster winner takes bounded single-shot aux blocks.
3. Token economics decides the rest. Loop cost scales with active params: a ~3B-active MoE against a 27B dense model is roughly 8× per token. Putting the dense model on the token-heavy path is backwards.
4. The familiar "cheap worker + smart orchestrator" heuristic inverts whenever the cheap-per-token model is also the better agent — then it becomes cheap agent driving, dense specialist on call. Check which condition holds before reusing the heuristic.
5. The one legitimate exception: task decomposition and planning are knowledge-heavy, and no benchmark isolates them. If recommending a strong model as planner, label it inference, not measurement.

## Aux-block probe before recommending a swap

Enumerate what is actually wired before proposing roles:

```bash
cd ~/.hermes && python3 - <<'EOF'
import yaml
c = yaml.safe_load(open('config.yaml'))
m = c.get('model', {})
print('primary:', m.get('provider'), m.get('model'), m.get('base_url'))
for k, v in (c.get('auxiliary') or {}).items():
    if isinstance(v, dict):
        print(f'aux.{k}:', v.get('provider'), v.get('model'))
EOF
```

Split the result by flavour:

- Knowledge-flavoured (knowledge-cluster model earns its keep): `compression`, `web_extract`, `curator`, `triage_specifier`, `kanban_decomposer`, `background_review`.
- Mechanical (cheapest adequate model): `title_generation`, `approval`, `monitor`, `tts_audio_tags`.
- Modality-bound: `vision` must go to a model that accepts images regardless of cluster.

## Co-residency arithmetic

Check memory arithmetic before saying two models need two boxes: NVFP4/FP8 footprints plus KV headroom against 121GB usable on a GB10. Small MoE + dense 27B-class model can sum to roughly 49GB, which is arithmetically one node with two vLLM instances on separate ports and memory fractions.

This is arithmetic, not a tested configuration: the "one model at a time on GB10" rule in SKILL.md stands until a smoke test shows both endpoints serving with structured tool calls 3/3. Present it as a pre-check, never as a validated setup.

## Output shape

- Verdict and the same-scale number in the first paragraph.
- One head-to-head table on shared benchmarks, grouped by cluster, with self-reported vendor numbers labelled.
- A short "where the split breaks down" paragraph — single-digit deltas are noise on vendor harnesses.
- Close with the concrete swap or role recommendation, plus what was not verified.
