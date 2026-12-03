# Shadow Hunter Collective Vault Conventions

Vault root: `/Users/zacharyporter/Documents/AI_Dev/Vault_01/`
Shadow-hunting sources: `raw/shadow-hunting/`
Fox vault sources: `raw/fox/`

## Wiki root
ShadowHunterVault wiki lives under `raw/shadow-hunting/wiki/`.
FOXVault wiki lives under `raw/fox/wiki/`.

## Entity page conventions
- Tags: `person` + role tags (`principal`, `operative`, `methodology`, `operations`, `program`, `cohort`, `brand`)
- Related links: always include JD Garrett, Tactical Evolution, Shadowhunters, and Shadow Hunter Collective when relevant
- Person pages should state their specific SHC/NARM/VIBE role, not just generic ops label
- Keep aliases in memory if alternate spellings exist: Alyeria Reed also appears as Alyeria Faith and Alyria Reed in transcripts; bootstrap_wiki.py scripts contain canonicalization rules

## Wikilink hygiene
- Obsidian breaks when a filename/link starts with `[` — rename file or sanitize link before it embeds as broken syntax
- Prefer clean links without vault-prefix paths (`Alyeria Reed`, not `FOXVault/wiki/entities/Alyeria Reed`)
- Check for `[[[` triple-bracket artifacts from copy/paste; normalize to `[[` in wiki pages

## Source page conventions
- `raw/fox/wiki/sources/*.md` and `raw/shadow-hunting/wiki/sources/*.md`
- Frontmatter: `title`, `source_type` (`primary`, `supporting`), `date_published`, `tags`, `related`
- Body: one-line description + transcript/file pointer
- Add `related:` wikilinks to all source pages

## Index conventions
- `raw/fox/wiki/index.md` — keep as a linked directory of major entities/programs/sources
- `raw/shadow-hunting/wiki/index.md` — catalog topics, entities, sources; update on every ingest

## Naming
Official brand name: **Shadow Hunter Collective**
- `Shadowhunters` = the apprenticeship cohort/program
- `Tactical Evolution` = separate intervention modality, distinct tier from the Core MAPS-first methodology
- 5 Ts, 10 As, MAPS first, VIBE, The MAP (yellow-pad diagram)
