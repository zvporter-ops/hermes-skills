# Fathom Transcript Skipping Bug (2026-08-06)

## Symptom
`synthesize_claims.py` returns `processed: 0` even though new Fathom transcripts exist in `raw/transcripts/fathom/` with matching briefs.

## Root Cause
Two-level failure:
1. `run()` in `synthesize_claims.py` only scanned `raw/transcripts/` for `.txt` files, missing `.md` transcripts in `raw/transcripts/fathom/`.
2. `brief_path_for_transcript()` only scanned `raw/transcripts/` for briefs, missing briefs in `raw/transcripts/fathom/`.

## Fix Applied
`scripts/synthesize_claims.py` `run()` now scans for `.md` and `.txt` in both directories.

## Workaround for Old Runs
```bash
cp "raw/transcripts/fathom/brief - <stem>.md" "raw/transcripts/brief - <stem>.md"
python3 scripts/synthesize_claims.py --target "<stem>"
```

## Detection
If you see `processed: 0` but know new transcripts exist:
1. `ls raw/transcripts/fathom/*.md | grep -v brief` — check for raw transcripts
2. `ls raw/transcripts/fathom/brief*` — check for briefs
3. If both exist, they're being silently skipped.
