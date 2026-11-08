# Chromium-family profile paths (macOS)

All paths under `$HOME/Library/Application Support/`:

| Browser | User data root | Profiles |
|---|---|---|
| Arc | `Arc/User Data` | `Default`, `Profile 2`, … |
| Chrome | `Google/Chrome` | `Default`, `Profile 1`, … |
| Brave | `Brave-Browser` | `Default`, `Profile 1`, … |
| Edge | `Microsoft Edge` | `Default`, … |
| Chromium | `Chromium` | `Default`, … |
| Safari | n/a (keychain + `~/Library/Safari/`) — not a Chromium DB | — |

Files per profile: `Login Data` (logins), `Cookies` (session cookies),
`Web Data` (autofill). All are SQLite and all are locked while the browser runs.

## Discover profiles and logins in one pass

```python
from hermes_tools import terminal
import os
scratch = os.path.expanduser("~/.hermes/cache/scratch")
for prof in ["Default", "Profile 1", "Profile 2"]:
    src = f"$HOME/Library/Application Support/Arc/User Data/{prof}/Login Data"
    dst = f"{scratch}/arc-{prof.replace(' ','')}.db"
    out = terminal(f'cp "{src}" "{dst}" 2>/dev/null && sqlite3 "{dst}" "select origin_url, username_value from logins where origin_url like \'%<domain>%\';"')
    print(prof, out["output"])
```

## Useful queries

```sql
-- which sites have saved logins at all
select origin_url, username_value from logins order by origin_url;
-- count, to confirm you read the right profile
select count(*) from logins;
-- session cookies for a host
select host_key, name, expires_utc from cookies where host_key like '%example.com%';
-- does a session cookie still have a future expiry? (Chromium epoch: microseconds since 1601-01-01)
select name, datetime((expires_utc/1000000)-11644473600,'unixepoch') from cookies where host_key like '%example.com%';
```

## Interpreting results

- `username_value` populated + site absent from `browser_vault` → the user has a
  saved password in that browser even though Hermes has no vault entry.
- Framework session cookies present → assume authenticated; verify in the browser
  rather than re-authenticating.
- `Error: in prepare, database is locked (5)` → the browser is running; copy the
  file to scratch and query the copy (never retry the live file).
- Empty result on `Default` with a non-zero count on another profile → the user
  logs in from that second profile; report which one.
