# Orphan detection normalization

When reporting orphans for transcript-heavy vaults, normalize titles and slugs before labeling a page as orphaned.

- Use first H1 title when present; fall back to stem/title-cased filename.
- Build a canonical mapping from known filename variants to index link labels; check both before marking orphaned.
- Case-insensitive matching is required for noisy transcript stems.
- Only report a page as orphaned when it has no inbound wiki links under any recognized representation.

# Asteroid-belt edges

For large transcript corpora, generate outbound cross-links from groups into core concept/entity pages.

- Add stable sections like `## See also` rather than inline mentions, so further bulk operations remain deterministic.
- Prefer deterministic per-stem routing over generic search; store the route table alongside the generation script so replication is easy.
- Tag concept pages linked from transcripts as content hubs so further cross-link cycles can be centered there.
