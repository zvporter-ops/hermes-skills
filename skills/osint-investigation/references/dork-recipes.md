# Search Operator Recipes

Use these exact operators in web_search / web_extract.

## Person
- `"Full Middle Name Last"` - disambiguates middle name
- `"First Last" "<city>"` and `"First Last" attorney OR lawyer OR broker`
- `"bar number"` or `"licence number"` as quoted string
- `"phone" OR "phone-formatted"` - exact-string phone pivot
- `"email@domain"` - quoted email; reveals filings and PDFs

## Domain / infrastructure
- `site:crunchbase.com OR site:opencorporates.com "<domain>"`
- `"<domain>" -site:<domain>` (mentions elsewhere)
- `web.archive.org/cdx/search/cdx?url=<domain>&output=json` (first-seen)
- `crt.sh/?q=%25.<domain>&output=json` (subdomains)

## Document / PDF mining
- `filetype:pdf "<name or licence number>"`
- `site:courts.gov OR site:courtlistener.com "<name>"`
- `site:storage.courtlistener.com "<email or bar number>"`
- `site:trellis.law "<name>"`

## Registry / records
- Texas Comptroller: `site:comptroller.texas.gov` never needed - use search UI prefix rule
- `site:topverdict.com "<name>"` (verify claimed settlement badges)
- `site:law360.com "<name>"` or case number

## Disambiguation guards
- Add `-site:linkedin.com` when hunting court filings
- Add `-"<common name variant>"` when a same-name person pollutes results
- Prefer exact middle initial `"First C. Last"` over bare name
