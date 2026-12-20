# Verification Ledger

Every claim in a dossier carries one tag and its source.

| Tag | Meaning | Example |
|---|---|---|
| `VERIFIED` | From an official registry / court filing / primary source | State Bar licence number; court case number |
| `SELF-REPORTED` | Subject's own site, bio, marketing | "Veteran Owned"; law-school concentration |
| `INFERRED` | Logical link from two or more verified facts; state the reasoning | "Suite 850 shared with co-counsel firm" |
| `NOT FOUND` | Searched and returned zero; record query + source + date | "No Texas entity under 'CHAVEZ & COLE' (Comptroller, 2026-12-19)" |
| `EXCLUDED` | Same-name person/entity ruled out; record why | "Michael Coles P.C. - different bar number" |

## Rules
- A claim without a source URL and retrieval date does not go in the dossier.
- Negative results are first-class findings; never omit them.
- Never upgrade `SELF-REPORTED` to `VERIFIED` without an independent source.
- When two sources disagree, keep both, mark the resolution or the open conflict.
- Quote registry "as-of" timestamps for status fields (franchise-tax status changes).
- PII (home address, personal phone) stays in the dossier file; chat states the decision facts only.
