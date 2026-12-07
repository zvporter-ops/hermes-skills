# Example Vault Conventions (template)

Vault root: `~/Documents/knowledge-base/` (replace with your own)
Domain sources: keep each domain's raw material separate (`raw/<domain>/`)

## Wiki root
Per-domain wiki lives under `raw/<domain>/wiki/`.

## Entity page conventions
- Tags: `person` + role tags (`principal`, `operative`, `methodology`, `operations`, `program`, `cohort`, `brand`)
- Person pages should state the specific role, not just a generic ops label
- Keep aliases in memory if alternate spellings exist (e.g. First Last vs First-middle Last); your bootstrap scripts own the canonicalization rules

## Wikilink hygiene
- Obsidian breaks when a filename/link starts with `[` — rename file or sanitize link before it embeds as broken syntax
- Prefer clean links without vault-prefix paths (`Jane Doe`, not `raw/<domain>/wiki/entities/Jane Doe`)
- Check for `[[[` triple-bracket artifacts from copy/paste; normalize to `[[` in wiki pages

## Source page conventions
- `raw/<domain>/wiki/sources/*.md`
- Frontmatter: `title`, `source_type` (`primary`, `supporting`), `date_published`, `tags`, `related`
- Body: one-line description + transcript/file pointer
- Add `related:` wikilinks to all source pages

## Index conventions
- `raw/<domain>/wiki/index.md` — catalog topics, entities, sources; update on every ingest
# (single index line only) — catalog topics, entities, sources; update on every ingest

## Naming
Pick one official brand spelling and keep it stable across pages.
- Cohort/program name, intervention modality name, and methodology name are distinct — one per line here
