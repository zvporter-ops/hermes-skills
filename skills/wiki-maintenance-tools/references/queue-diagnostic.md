# Queue Diagnostic Procedure

Use when `synthesize_claims.py` returns `processed: 0` to determine whether the pipeline is actually caught up or there's a real gap.

## The Script

Run `python3 scripts/debug_queue.py` from the vault root. It outputs:
1. All 26 state file stems
2. All brief files on disk matching `brief - *.md`
3. For each brief: whether it has a matching raw `.txt` file, and whether it's in the state file

## Interpretation

- **All briefs with .txt matches are IN STATE → Pipeline is caught up.** No action needed.
- **Briefs marked NOT IN STATE but NO RAW → These are md-derivatives.** They were generated from `.md` source files (not `.txt` transcripts). The pipeline silently skips these because there's no raw transcript to extract claims from. This is expected behavior.
- **Briefs marked NOT IN STATE but RAW OK → Real gap.** Either the `.txt` filename doesn't match any variant the script tries (exact, `:`→`_`, ` `→`_`), or the state file is corrupted.

## Common Stem Variant Pattern

From the 2026-08-07 run: 36 brief files on disk, but only 26 unique stems. The extras are underscore variants:
- `4_11_26` (underscore) has no raw file → brief is orphaned
- `4:11:26` (colon) has `raw/4:11:26.txt` → processed correctly

## Quick Check (no script)

```bash
# Count state lines
wc -l wiki/.last-synthesized.txt
# Count briefs with matching .txt
grep -L "^" wiki/.last-synthesized.txt | while read stem; do
  [ -f "raw/transcripts/${stem}.txt" ] && echo "$stem OK"
done | wc -l
```

If both numbers match, pipeline is caught up.
