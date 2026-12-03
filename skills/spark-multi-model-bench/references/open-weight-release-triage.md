# Triaging a newly released open-weight model for a client box

Use before spending download/serve time. The question is never "is it good" but "does it fit this box and this client's named tasks."

## 1. Verify the premise
- Vendor release post, model card page, and `huggingface.co/<org>` models listing. The org page is authoritative for *what actually exists* — blog posts announce flagships, the org page shows the small siblings people actually deploy.
- Distinguish "announced on a hosted platform" from "weights published". A model can be API-only for a week or two before Apache-2.0 weights land, and the hosted-only window is not deployable.
- Report the licence explicitly. Apache 2.0 (+AUP) is what makes a paid client install legal; anything more restrictive changes the offer.

## 2. Footprint math (do this before anything else)
Rough 4-bit sizes: `params × ~0.55 bytes ≈ GB`.

| Total params | ~4-bit footprint | Fits one 128GB Spark? |
|---|---|---|
| 25–30B (dense or MoE) | 14–20GB | Yes, comfortably |
| 100–125B MoE | 55–70GB | Yes, tight but workable |
| ~275B | ~150GB | No |
| ~600B | ~300GB | No — three boxes + distributed serving |
| ~1T | ~550GB | No |

Caveats that move the number:
- MoE active-parameter count is *not* the memory number — total params drive the checkpoint size, active params drive the speed.
- Looped/recurrent architectures activate more weights per token than their active-param count implies (extra passes over shared layers), so tokens/sec lands lower than the parameter count suggests.
- Add KV cache on top: budget ~15–30% of the box for long-context work. A 70GB checkpoint at 256K context is not a 70GB problem.
- GGUF quants run smaller than the native checkpoint (an IQ4_NL build can be a few GB under the vendor's NVFP4 size) but the vision projector is a separate file.

## 3. Read Limitations before the benchmark table
Vendor model cards bury the disqualifiers at the bottom. Look specifically for:
- hallucination / factual-recall rate vs. same-size rivals,
- "may take destructive actions without confirmation",
- "may not report the outcome of its work accurately",
- repetitive reasoning loops (and the vendor's own recommended turn/token caps),
- degraded performance in long multi-turn conversations.

For research/OSINT deliverables, a low non-hallucination rate is disqualifying unless the harness forces citations and a verification pass. Write that into the recommendation, not into a footnote.

## 4. Map benchmarks to the client's named tasks
Build a table with one row per task the client actually described, and put the same-size rival next to it. Typical axes:

| Client task | Benchmark that actually predicts it |
|---|---|
| OSINT / public-data research | BrowseComp, DeepSearchQA, MCP Atlas, LongBench v2, GraphWalks/MRCR at long context |
| Recurring client briefings | long-context retrieval + tool orchestration + cost/speed at steady state |
| Deck / PPTX / office artifacts | AA-Briefcase, GDPVal, AutomationBench, plus agentic coding scores if the render path is code |
| Coding-agent work | SWE-bench Verified/Pro, DeepSWE, Terminal Bench |

Rules:
- An aggregate index (AA Intelligence Index, Vals) is a tiebreaker, never the argument.
- Vendor tables are self-reported. Say "vendor-reported" in the deliverable and note the comparison set is chosen by the vendor.
- Search-agent scores are frequently measured **with harness-level compaction** — accuracy on long uncompacted tool histories will be lower than the headline. A 1M-token context is a capacity ceiling, not a validated accuracy envelope. Check whether the model card states the harness.

## 5. When the model wins one axis and loses another
Do not average the axes into a single verdict. Recommend the split:
- use the model that wins the client's *primary* axis as the engine,
- pair it with a same-size rival that wins the *secondary* axis (both usually fit in 128GB with KV room),
- or keep one model and change the pipeline: have it emit a structured plan (JSON: sections, bullets, chart specs, sourced claims) and render deterministically with a template (`python-pptx`, HTML→PDF). The strong coding scores make the renderer path viable even when the office benchmark is weak.

## 6. Close the loop honestly
End with a "what was NOT verified" section listing: no live inference test, no independent benchmark replication, no test of any proposed workaround. Then give the concrete next step (pull quant → serve → three real client tasks). Published benchmarks are not measurements on the user's hardware, and saying so is part of the deliverable.

## Probe pitfalls
- macOS ships no `timeout` binary. Wrap ssh with its own flags instead: `ssh -o BatchMode=yes -o ConnectTimeout=8 user@host "cmd"`.
- Check the documented SSH user in this skill's Hardware section before concluding the box is unreachable. A wrong username returns `Permission denied (publickey,password)`, which reads exactly like an auth failure — verify the user first, then the network.
- Establish whether a live test is even possible before promising one: local Mac RAM vs. the model's stated floor, free disk for the checkpoint, and reachability of the target box. State the gap in the deliverable rather than implying a test happened.
