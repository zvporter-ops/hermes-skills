---
name: osint-investigation
description: "Use when investigating any subject via public records."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [osint, investigation, public-records, research]
    related_skills: [org-footprint-osint, profile-account-scrape, fraud-tip-osint, unbroker]
---

# OSINT Investigation (general subject router)

## When to Use
Trigger phrases: "OSINT on X", "investigate <person/brand/handle>", "find everything about <email/phone/domain>", "who is behind <domain>", "dossier on X".

Route away instead (do not duplicate):
- Company / org / brand due diligence -> `org-footprint-osint`
- Person profiled only from Instagram / YouTube -> `profile-account-scrape`
- Payment-program fraud / whistleblower tips -> `fraud-tip-osint`
- Removing your own data from data brokers -> `unbroker`

Everything else -> this skill.

## Hard rules
- Public sources only. No login-wall scraping, no captcha breaking, no purchased breach dumps.
- No personal Instagram session for scraping (see `profile-account-scrape` session-safety).
- Never invent an identifier. Every value in the dossier carries a source URL and retrieval date.
- A zero result is a finding: record query, source, date, "no result".
- Label inferred links INFERRED. A name collision is not a confirmation - require two anchors (e.g. name + bar number, or name + city + phone).
- PII lives in the local dossier file, not in chat. Chat gets decision-relevant facts + the file path.
- No abstention prelude: if the request says OSINT/investigate, go straight to public sources.

## Workflow
0. **Check prior work.** `fact_store(action='probe', entity='<subject>')`; look in `~/Documents/AI_Dev/osint/` for existing dossiers.
1. **Anchor identity.** Collect unique identifiers: full legal name + middle name, licence/bar number, city/state, phone, email, domain. Require two anchors before accepting any match.
2. **Seed expansion.** Every identifier becomes a pivot:
   - name -> licensed-profession registry -> court docket -> address -> domain -> WHOIS
   - phone variants -> exact-string search; email -> domain, Gravatar, GitHub commit search
   - domain -> registrant, DNS, CT subdomains, archive history
   - street address -> exact suite string (shared suites reveal co-counsel / office-share links)
3. **Technical scripts** (JSON to stdout), raw output saved to `~/Documents/AI_Dev/osint/<slug>-<date>/raw/`:
   - `scripts/rdap_lookup.py <domain|ip>`
   - `scripts/dns_lookup.py <domain>`
   - `scripts/ct_subdomains.py <domain>`
   - `scripts/github_lookup.py <login>`
   - `scripts/username_sweep.py <handle>`
   - `scripts/phone_variants.py +19724540392`
   - `scripts/courtlistener_search.py "<name/bar number/email>" --type r|o` (API if `COURTLISTENER_API_TOKEN` set, else HTML scrape)
   - `scripts/texas_entity_lookup.py "<NAME>"` (public Comptroller JSON endpoint + prefix variants)
4. **Open-web lanes** from `references/subject-lanes.md`, batched in parallel (web_search / web_extract / browser). For Texas registry detail use the `org-footprint-osint` skill's texas-registry-lookups reference, plus the prefix rule below.
5. **Ledger.** Tag every claim per `references/verification-ledger.md`: VERIFIED, SELF-REPORTED, INFERRED, NOT FOUND.
6. **Dossier.** Fill `templates/dossier.md`; write to `~/Documents/AI_Dev/osint/<slug>-dossier-<YYYY-MM-DD>.md`. Chat reply: 4-5 decision facts, open gaps, file path.
7. **Store** a compact `fact_store` pointer with key caveats.

## Pitfalls learned from live runs
- **RDAP flakes on non-.com TLDs** (`rdap.org` timed out on `.law`). The script already falls back to IANA referral -> registry whois. Never report "no WHOIS available" without the fallback.
- **Texas Comptroller search is prefix-only.** `MICHAEL COLE` will not return `LAW OFFICE OF MICHAEL COLE`. Test prefixes (`LAW OFFICE OF`, `LAW OFFICES OF`, `THE`) and single-letter collisions (`Cole` vs `Coles`) before recording a zero.
- **Suite-level address pivot.** Searching the exact suite surfaced a co-counsel office-share that the street address alone missed.
- **Directories are stale.** Avvo / LinkedIn company page / Expertise.com lag years behind court filings. Cite the newest filing for current address and counsel of record.
- **Registry name is not the brand.** Sole practitioners often have zero franchise-tax entities. Report "no entity found", not "no business".
- **Texas Comptroller has a public JSON endpoint.** `https://comptroller.texas.gov/data-search/franchise-tax?name=<q>` answers without an API key (the `api.comptroller.texas.gov` docs need a key, this one does not). `texas_entity_lookup.py` wraps it and auto-tries `LAW OFFICE OF`, `LAW OFFICES OF`, `THE` prefixes. If a broad name returns `Search will return N entries`, narrow it.
- **CourtListener API needs a token** (401 without one), but the public HTML search works unauthenticated. `courtlistener_search.py` handles both; set `COURTLISTENER_API_TOKEN` for structured API results.
- **CourtListener PDFs leak service emails, faxes, and counsel of record.** Searching a bar number or filing email finds dockets and co-counsel networks fast.
- **FINRA drops non-disciplinary former brokers** roughly 10 years after departure; absence is not proof a broker claim is false.
- **Stale website copy is a lead.** Live site body text differing from the footer address tells you which address is current.
- **Handle hits are not identity.** `username_sweep.py` found many real profiles for the same handle belonging to different people; confirm with a cross-link or bio match.
- **Some sites 403 automated fetches** (Reddit, Medium, Behance). Report those as `blocked_or_unknown`, then check manually with the browser tool if it matters.
