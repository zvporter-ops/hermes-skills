---
name: vault-source-automation
description: >
  Ingest authored sources into the Obsidian vault as vault-safe markdown
  source pages, without touching transcripts or index.md. Creates bounded
  source/concept pages with provenance, frontmatter, and actionable takeaways
  for new PDFs, transcripts, or sources.
trigger:
  - "run that"
  - "add this source"
  - "ingest"
  - "source automation"
  - "new transcript"
---

# Vault Source Automation

## Inputs

- `source_path` — the file to ingest
- `user_request` — what the user asked for
- `vault` — `$VAULT_ROOT`
- `schema_path` — `$VAULT_ROOT/wiki/SCHEMA.md`
- `outdir` — `$VAULT_ROOT/wiki/sources`

## Behavior

- Never edit `wiki/index.md`.
- Never edit existing transcripts in `raw/transcripts` or `wiki/transcripts`.
- Never overwrite primary source files; create new derived pages only.
- Default to source/concept pages only; do not synthesize into concept pages unless explicitly requested.
- Include schema-valid frontmatter and tags on every created page.
- Preserve provenance: mark summarized vs copied content when possible.
- If no protected paths were modified, say so explicitly.

## Procedure

1. Read `SCHEMA.md` first to confirm vault conventions and tag taxonomy.
2. Read the `source_path` using pdf/txt extraction.
3. Identify the author/topic, and core definitions.
4. Create one main source page plus narrow concept/source pages when the text is long.
5. Write only to the configured outdir or raw wiki subfolders.
6. If requested, suggest follow-up synthesis without performing it until approved.
7. Report created files and explicitly confirm no protected paths were modified.

## Policy

- Quote sparingly; prefer summaries with page/section references.
- Do not copy large verbatim blocks from copyrighted sources.
- If the source is confidential or sensitive, summarize instead of quoting.
