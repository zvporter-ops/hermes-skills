# Subject-Type Lanes

Every lane records: query, source URL, retrieval date, result or "no result".

## Person

| Lane | How | Notes |
|---|---|---|
| Fact store + local dossiers | `fact_store probe`, list `~/Documents/AI_Dev/osint/` | Reuse first |
| Profession licence | Attorney: State Bar of Texas Find-a-Lawyer. Finance: FINRA BrokerCheck API. Medical: state board + NPI. Contractor/engineer: TDLR. Real estate: TREC | Always the strongest anchor: name + licence number |
| Court records | `scripts/courtlistener_search.py "<name/bar/email>" --type r` (no key needed via HTML), Justia, Trellis.law, county district clerk, PACER for federal | PDFs leak service emails, phone, fax, co-counsel |
| Texas registry | `scripts/texas_entity_lookup.py "<NAME>"` (public Comptroller JSON endpoint, auto-tries prefixes), SOSDirect | Try `LAW OFFICE OF`, `LAW OFFICES OF`, `THE`, and surname collisions |
| Social / professional | LinkedIn, Avvo, Expertise, Justia, LawInfo, Facebook, Instagram, X, YouTube, TikTok | Check company page address vs current filing |
| News / verdicts | TopVerdict lists, Law360, local press, trade press | Verify every self-claimed badge |
| Phone / email pivots | `phone_variants.py`; quoted exact strings; Gravatar MD5; GitHub commit search | |
| Address / suite pivot | Exact suite string, county appraisal district (DCAD), permit records (TDLR TABS) | Shared suites = co-counsel links |
| Domain pivot | RDAP/whois for domain owned by subject; reverse-WHOIS names | Registration date often tracks career milestone |

## Username / handle
- `scripts/username_sweep.py <handle>`
- Handles are heavily reused: "found" means the URL resolves, not that it is the same person. Confirm by bio, linked site, photo, or cross-link before counting it.
- Read profile bio, links, cross-platform reuse, earliest post dates.
- Search the exact handle in quotes; check archived (Wayback) versions.

## Email
- Domain: `dns_lookup.py`, `rdap_lookup.py`, MX hosting (M365 vs Google vs self-hosted)
- Gravatar: `md5(lowercased email)` -> `gravatar.com/avatar/<hash>?d=404`
- GitHub commit search: `author-email:<email>` (public events / API)
- Quoted exact string search; breach-existence check via public UI (no login, no dumps)

## Phone
- `scripts/phone_variants.py <number>` -> all punctuation variants + quoted search strings
- Search each variant; watch for recycled / virtual numbers showing unrelated businesses

## Domain
1. `scripts/rdap_lookup.py <domain>` (RDAP + IANA-referral whois fallback)
2. `scripts/dns_lookup.py <domain>` (A/AAAA/MX/TXT/SPF/DMARC/NS/CNAME/SOA)
3. `scripts/ct_subdomains.py <domain>` (crt.sh, certspotter fallback)
4. HTTP headers: `curl -sSI` (server, CSP, hosting fingerprint)
5. Wayback first-seen: `web.archive.org/cdx/search/cdx?url=<domain>&output=json&fl=timestamp,statuscode&collapse=timestamp:6&limit=25`
6. Reverse-WHOIS pivots (registrant redacted on most gTLDs; state/country fields may remain)
7. Gravatar check for role emails (`info@`, `michael@`): `md5(lowercased email)` -> `gravatar.com/avatar/<hash>?d=404`

## IP
- `rdap_lookup.py <ip>` -> RDAP (ARIN) / whois NetName, OrgName, CIDR
- Reverse DNS, hosting provider, optional Shodan only if key exists
