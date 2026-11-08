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
inputs:
  - source_path
  - user_request
  - vault: $VAULT_ROOT
  - schema_path: $VAULT_ROOT/wiki/SCHEMA.md
  - outdir: $VAULT_ROOT/wiki/sources
behavior:
  - Never edit wiki/index.md.
  - Never edit existing transcripts in raw/transcripts or wiki/transcripts.
  - Never overwrite primary source files; create new derived pages only.
  - Default to source/concept pages only; do not synthesize into concept pages unless explicitly requested.
  - Include schema-valid frontmatter and tags on every created page.
  - Preserve provenance: mark summarized vs copied content when possible.
  - If no protected paths were modified, say so explicitly.
procedure:
  - Read SCHEMA.md first to confirm vault conventions and tag taxonomy.
  - Read the source_path using pdf/txt extraction.
  - Identify the author/topic, and core definitions.
  - Create one main source page plus narrow concept/source pages when the text is long.
  - Write only to the configured outdir or raw wiki subfolders.
  - If requested, suggest follow-up synthesis without performing it until approved.
  - Report created files and explicitly confirm no protected paths were modified.
policy:
  - Quote sparingly; prefer summaries with page/section references.
  - Do not copy large verbatim blocks from copyrighted sources.
  - If source is confidential or sensitive, summarize instead of quoting.
