---
name: confidence-gated-pipeline
description: Structured evaluation with confidence gating. Use when analyzing claims, code, or any task needing verification before conclusion.
version: 1.0
---

# CGP: Confidence-Gated Pipeline

## Trigger
Use when a task requires:
- Verifying a claim or hypothesis before concluding
- Distinguishing between what you know vs. what you're inferring
- Producing output with explicit limitations
- Handling high-stakes decisions where hallucination is costly

## The Three Phases

### Phase 1: Confidence Evaluation
Before generating any conclusion, evaluate the claim/approach:
- **High confidence**: Strong evidence, clear verification path
- **Medium confidence**: Some evidence, needs refinement
- **Low confidence**: Weak evidence, needs significant context

### Phase 2: Context Refinement (if confidence < high)
- Identify what context is missing
- Retrieve bounded, relevant context (avoid vault bloat)
- Refine the analysis based on new information

### Phase 3: Final Response
Generate structured output with:
- **Answer**: Direct response to the query
- **Limitations**: Explicit boundaries of what you can't verify
- **Recommendations**: Actionable next steps if gaps exist

## Implementation

### Quick Start
```python
from orchestrator import cgp_orchestrator

result = cgp_orchestrator("Is this claim true: sparse models run on consumer hardware?")
print(result['answer'])
print(result['limitations'])
```

### Usage in Python
```python
from orchestrator import cgp_orchestrator

result = cgp_orchestrator(query="Claim to evaluate")
# result contains: answer, limitations, recommendations, confidence
```

### Usage in Cron Jobs
```yaml
# In cron job prompt, instruct:
"Use the CGP flow:
1. Evaluate claim confidence first
2. Retrieve context if confidence < high
3. Generate final answer with limitations"
```

## Pitfalls
- **Don't skip Phase 1**: Even if you think you know the answer, explicitly state confidence
- **Don't over-context**: Bounded context is better than full-vault dump
- **Don't hide limitations**: Explicitly state what you can't verify
- **35B models need separation**: Don't try to get confidence + answer in one prompt
- **Treat marketing text as a claim, not evidence**: A product README, vendor page, or institutional brochure is Phase-1 input to be verified, never the verification itself — pull independent evaluation evidence (benchmarks, papers, primary funding/admission pages) before recommending adoption or building a plan on it.
- **When sources conflict, do not silently pick a winner**: If two plausible-looking sources disagree (e.g. two institution pages listing different affiliations or requirements), say "unresolved, verify this way" and give the exact resolving step (which page to re-read, who to email). A guessed certainty costs more than an honest gap.
- **A silent-empty probe proves nothing**: a broken/misconfigured probe and a genuinely clean target both return zero results — verify the probe can return rows (fetch a control you know exists) before treating "nothing found" as fact; and when one HTTP client fails (TLS/cert trust errors), re-probe the same endpoint with a second client (e.g. curl) before concluding the endpoint is down.
- **The gate's evidence set is the retrieval, not the turn**: a reply grounded in tool output (a commit SHA, a test count, a file path) flags every one of those identifiers as unsupported, because no retrieved passage contains them, and the run reports near-zero internal support over text that is fully grounded. Feed the turn's tool output into the evidence set before gating, or scope the gate to answers whose support came from the corpus; treat an all-soft-flags run over tool-grounded text as a scope mismatch, never as a fabrication finding.
- **Fit checks beat generic advice**: When judging whether X (tool, program, workflow) fits the user's setup, evaluate against the user's ACTUAL configuration and materials (read local files, live endpoints, real transcripts/records first), not against the tool's own description of its target environment.

## Integration with Other Systems

### With Wiki/Vault
Results saved as structured wiki pages in `wiki/sources/`:
```markdown
---
type: research
title: "Research Title"
date: "2026-08-08"
---

## Answer
{answer}

## Limitations
{limitations}

## Recommendations
{recommendations}
```

### With Cron Jobs
For recurring evaluation tasks:
```yaml
schedule: "weekly"
prompt: |
  Use CGP to evaluate:
  1. What topics need research this week?
  2. Evaluate each topic's confidence
  3. Save results to wiki/sources/
```

### With Agent Memory
After research completes, save key findings:
```python
fact_store(action='add', content='Colibri engine: 744B sparse models on consumer hardware via SSD→RAM streaming', category='project', tags='ai, research, colibri')
```

## Domain Adaptation

The CGP pattern works for any evaluation task:

| Domain | Phase 1 | Phase 2 | Phase 3 |
|--------|---------|---------|---------|
| Code review | Is code sound? | Pull relevant patterns | Final review |
| System ops | Is change safe? | Pull logs/history | Final recommendation |
| Content creation | Is angle unique? | Pull existing wiki | Final draft |
| Debugging | Root cause? | Pull logs/session | Final diagnosis |

## Verification

To verify CGP is working:
1. Run: `python orchestrator.py --test` (if implemented)
2. Check: Confidence scores are explicit in output
3. Check: Limitations are always included
4. Check: Recommendations are actionable if gaps exist

## Notes
- This pattern is specifically designed for 35B parameter models
- Smaller models (<13B) may need even more separation
- Larger models (70B+) can sometimes handle 2-phase instead of 3
- The key insight: **separate evaluation from execution**
