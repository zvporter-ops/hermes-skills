---
name: browser-session-reuse
description: Use when a site needs the user's saved browser login.
version: 1.2.0
author: Hermes Agent
tags: [browser, login, credentials, session, macos, keychain, arc, chrome, brave]
metadata:
  hermes:
    tags: [browser, login, credentials, session, macos, keychain, arc, chrome, brave]
    related_skills: [instagram-automation-workflows, instagram-saved-reels, fathom-transcript]
---

# Browser session reuse

Goal: get the user into a site (or get an agent into a site on their behalf) using
the login they ALREADY have — saved password in their real browser, or a live
session cookie — without the plaintext ever entering the transcript, a state file,
or a log line.

## When to Use

- "Log into this using my keychain / saved password / Arc / Chrome."
- "X has my login" after a site hit a login wall in the automation browser.
- A member-only page must be opened or read and the user expects the agent to get
  past the wall.
- "Can you access my <site>?" — read the account's real data (dashboard, products,
  orders/sales, payouts, library) and report figures, not just "it opens".
- An unattended run needs to know whether a site is reachable with an existing
  session before it can be scheduled.
- A registration/signup form must be completed in the user's own browser from
  identity data the agent already holds (library card, account registration,
  portal enrolment).

## Always-on rules

- **The secret may be decrypted in-process; it must never be printed, logged, saved to a
  file, or requested in chat.** This user has explicitly asked for automated credential
  use, so reading their own browser's saved logins and typing them into the page is the
  sanctioned path: run `~/.hermes/scripts/cred_fill.py` (recipe:
  `references/saved-login-decryption.md`) and report only a masked prefix (`first char +
  ***`) plus length. Never paste a plaintext secret into chat, a state file, or a log line.
- **Do not ask the user to retype a password you can decrypt.** Asking is the failure they
  call out; the browser's own `Login Data` is the source, and only when no entry exists
  does the fill become theirs.
- **Financial origins are refused by default.** `cred_fill.py` blocks banks and payment
  processors unless `--allow-financial` is passed. Do not add that flag on your own
  initiative — name the site and ask first.
- **2FA codes, passkeys, card numbers and CVCs stay user-only, always.** No exception, no
  "just this once", even when the value is visible on the page.
- **Read the user's browser DBs read-only.** Copy the sqlite file to the scratch
  dir, query the copy. Never `sqlite3` a live `Login Data` / `Cookies` in place and
  never write to it.
- **Test "already logged in" before anything else.** Most of these requests are
  already satisfied by a live cookie session. Verify that first; it costs two calls.
- **Say what you are doing in the first message.** A login attempt runs several
  tools in sequence; state the plan and the current step up front instead of a
  silent tool loop — this user interrupts with "what are you doing" when a run
  goes dark, and that interruption wastes the whole attempt.
- **Batch the profile reads.** One `execute_code` call that checks Login Data and
  Cookies for the candidate profiles; do not spend a call per file.

## Procedure

### 1. Find which browser actually holds the login

Ask or infer from what the user says ("Arc has my login" → Arc). Never assume the
agent's automation browser has it — a clean automation profile is normally logged
out of everything. Per-browser profile paths and the exact SQL are in
`references/chromium-profile-paths.md`.

### 2. Read saved logins (username only)

```bash
cp "$HOME/Library/Application Support/Arc/User Data/Default/Login Data" "$SCRATCH/arc-logins.db"
sqlite3 "$SCRATCH/arc-logins.db" "select origin_url, username_value from logins where origin_url like '%<domain>%';"
```

- `username_value` is plaintext → gives you the account identifier to report.
- `password_value` is an AES-128-CBC `v10` blob keyed by the per-browser
  "<Browser> Safe Storage" keychain item. `cred_fill.py` derives that key, decrypts the
  blob in-process and types it into the live tab without ever printing it; keychain item
  name, PBKDF2 parameters, the openssl cross-check and the fill commands are in
  `references/saved-login-decryption.md`. A `v11` blob is app-bound encryption the script
  does not support — report that and stop rather than guessing at a key.
- `database is locked` means the browser is running — copy first, never retry the
  live file.
- Check every profile dir (`Default`, `Profile 2`, …); the login is often not in
  `Default`.

### 3. Check for a live session

```bash
cp "$HOME/Library/Application Support/Arc/User Data/Default/Cookies" "$SCRATCH/arc-cookies.db"
sqlite3 "$SCRATCH/arc-cookies.db" "select host_key,name from cookies where host_key like '%<domain>%';"
```

Session cookies for the target host (framework names like `_session`, `_kjb_session`
for Kajabi, `__cf_bm`, `AWSALB*`) mean the browser is probably still authenticated.

### 4. Verify the session in the user's real browser

```bash
open -a "Arc" "https://site/path"
```

Then, in one `computer_use` call:

```
computer_use(action='capture', app='Arc', mode='som')
```

The AX tree is the evidence: member nav (Store / My Library / avatar), course or
account content, and no `/login` in the tree = authenticated. A clean browser
redirecting the same URL to `/login` is the contrast that proves it. Read the
`vision_analysis` field for a layout description; it is routed automatically.

### 4b. Hand off a 2FA / passkey wall to the user, then verify

A second factor is the one thing you must not perform. When step 4 lands on a
2FA prompt: stop, tell the user the exact page that is waiting, and let them
finish it in their own window. Then verify — never assume.

- Re-open the target URL (`open -a "<Browser>" "https://site/path"`) and capture
  again. A dashboard/member nav in the AX tree is the proof.
- Cookie evidence for a *completed* login: the long-lived session cookie
  (`_gumroad_app_session`, `_session`, `_kjb_session`) sitting next to the 2FA
  marker (`*_two_factor_*`). Both present = the flow finished; session cookie
  alone after a wall = stale.
- If the user says "I logged in" but your capture still shows the old page, the
  capture is stale, not the login — wait 2–3s and re-capture before reporting
  anything back.

### 5. Only if step 4 shows a login wall

Order matters — exhaust the automated paths before handing anything to the user.

1. **`cred_fill.py` against the profile that holds the saved login** (steps 1–2). This is
   the normal path for this user: `check <domain>` first for masked proof, then `fill` /
   `fill2` against the live tab. Confirm `target: <url>` is the right origin before typing.
2. **`browser_vault(action='list')`** if there is no browser entry; use its fill path
   against the page the vault controls.
3. **The browser's own autofill** — focus the password field with `computer_use` and click
   the suggestion; the password never enters context.
4. **Hand off** — if none of the above applies, say which site has no saved entry and let
   the user type once in their own window (or save it to the vault through the masked
   prompt). Do not ask for the password in chat.

### 6. Walk the sections the user cares about, in one session

Do not open a new tab per page. Click the site's own nav links by AX element
index (`computer_use(action='click', app=..., element=<idx>)`) and capture after
each hop; the element indices stay stable across pages of the same app shell, so
sidebar links keep the same index on every page. Cover the pages that answer the
actual question (e.g. products, sales/orders, payouts, library) instead of
reporting only the landing page.

## Filling registration forms in the user's real browser

`browser_exec(..., local=true)` drives the user's real Chromium profile (cookies,
autofill, saved logins), which is the right lane for a signup form; do not re-key
the same values into the automation browser.

1. **Assemble the values from stores before typing.** Probe `fact_store` for the
   person's identity, and if this user has run `unbroker`, read the age-encrypted
   dossier (procedure in that skill) — name, DOB, email, address and ZIP are
   already there. It decrypts with `age -d -i age-identity.txt <dossier>.json.age`
   and carries `/identity/date_of_birth`, email, phone, street address and ZIP, so
   read it before composing any question. Ask only for what no store holds, and say
   which fields you could not source. Re-asking for data the user already supplied
   for another purpose is the failure they call out.
2. **Fill by label text, not by element id.** Server-postback forms
   (ASP.NET/Polaris-class) re-render on every partial submit and the ids captured
   earlier vanish, so an `#txtBirthdate`-style selector silently matches nothing.
   Find the field's label, walk up its ancestors until the container exposes the
   inputs, then set `.value` and dispatch `input` + `change`:

```python
js("""(() => {
  const norm=s=>(s||'').replace(/\\s+/g,' ').trim();
  const el=[...document.querySelectorAll('label,td,th,span,div')].find(e=>/^Email address/.test(norm(e.innerText)));
  let n=el, hops=0, inp=null;
  while(n&&hops<6){ inp=n.querySelector&&n.querySelector('input[type=text]'); if(inp)break; n=n.parentElement; hops++; }
  inp.value='x@example.com';
  inp.dispatchEvent(new Event('input',{bubbles:true}));
  inp.dispatchEvent(new Event('change',{bubbles:true}));
})()""")
```

   A split field (MM / DD / YYYY) is one label wrapping three inputs: take the
   container whose `input[type=text]` count is >= 3 and fill in order.
3. **Verify from the live DOM, not from the return value of your own fill.** Dump
   `[...document.querySelectorAll('input[type=text],input[type=password]')].filter(e=>e.offsetParent).map((e,i)=>i+': "'+e.value+'"')`
   and report filled/blank per index against it, plus a `capture_screenshot()`.
   Index-based dump also catches the field you thought you filled but did not.
4. **Distinguish an existing saved login from a secret the user is choosing.** A sign-in
   password that is already in `Login Data` gets filled by `cred_fill.py` (masked report
   only). A *new* password or PIN being created during registration is user-only: leave
   those cells empty, name them exactly, and let the user set and submit them.

## Reading data out of the AX tree

`capture(mode='ax')` truncates its inline list at ~100 elements, and the numbers
you need (totals, per-row values, payout amounts) are usually below that cut. The
response carries `elements_file` — a JSON list of every element with untruncated
labels. Parse it instead of re-capturing:

```python
import json
d = json.load(open('<elements_file path from the capture result>'))
els = d if isinstance(d, list) else d.get('elements', d)
for e in els:
    lb = (e.get('label') or '').strip()
    if lb and e.get('role') not in ('AXMenu', 'AXMenuItem', 'AXMenuBar', 'AXMenuBarItem'):
        print(e.get('role'), '|', lb)
```

This recovers full cell values, table rows, and headings in one call. Recipe and
the field map: `references/ax-tree-extraction.md`.

## Pitfalls

- **Do not quit or relaunch the user's browser with `--remote-debugging-port` to
  get CDP.** It kills their live tabs and, when an instance is already running,
  Chromium's singleton lock forwards the launch to that instance so the debug port
  never opens. Drive the running app with `computer_use` instead; only launch your
  own browser with a debug port when it is a profile you started.
- **Auth does not migrate between browsers.** Copying a cookie or `Login Data` DB
  from Arc into Brave/Chrome fails: each app encrypts with its own Safe Storage
  keychain item. "Log in with Arc's session" means driving Arc, not importing.
- **The agent's own CDP/automation browser stays logged out.** A live session in
the user's real profile does not carry to the Hermes debug profile (separate
profile dir, separate cookie jar), so a cron job cannot reuse it. Say so plainly
and give the two options: save the login to `browser_vault` for unattended runs,
or accept that each run needs the user's second factor.
- **`capture_after=true` can return the page you just left.** The AXPress is
delivered but the SPA route may not have painted yet; a follow-up `wait` (2–3s)
plus a fresh `capture` is what confirms the new title. Reporting from the stale
capture describes the wrong page.
- **Prefer Brave via `open -a "Brave Browser" "<url>"` over driving Arc.** The user prefers Brave; Arc window handling (Cmd+T/Cmd+L keypresses, frontmost tab confusion) cost several failed calls before Brave worked. After opening, `wait` then `capture(mode='som')`.
- **`capture` may report "no on-screen window matched" while the app process is still running** (e.g. after a new portal tab opened). Re-capture once after a short wait; if it still fails, report the window state honestly instead of guessing what's on screen — AXPress delivery is "effect not verified", so never retry an input just because the capture is missing.
- **When the routed vision call times out, fall back to `capture(mode='som')`** — the AX element list (or the `elements_file` JSON it names) still answers what is on screen.
- **A rendered page is not proof of login.** Cached HTML can display while the
  session is dead. Confirm with member-only nav/avatar or a request that would
  otherwise redirect to `/login`.
- **`browser_vault` is a curated store, not a dump of the user's browser.** A site
  missing from the vault says nothing about whether the user has a saved password
  in Arc/Chrome — check the profile DBs before concluding the login is unavailable.
- **Confirm the tab's origin before you fill it, and do not trust `browser_vault` to pick
  the tab.** It resolves against whatever tab its own session has frontmost, so a handoff
  can land on an unrelated origin — and then save a stub login against the wrong site. Read
  the target URL (`cred_fill.py` prints `target: <url>` on every run) and abort if the
  origin is not the one whose login you decrypted.
- **The CDP-bound tab is not the user's visible tab.** A debug connection attaches to one
  tab; the window the user is looking at can be a *different* tab of the same site, already
  signed in, while your bound tab sits on a checkpoint. Say which tab you drove, and prefer
  `browser_exec(local=true)` against the user's real profile for the fill.
- **A programmatically assigned `.value` is cleared by React-controlled and anti-bot forms.**
  Focus the field, then type with CDP `Input.insertText`; a `document.querySelector(...).value
  = x` assignment can render in the DOM and still vanish on the next partial submit.
- **Check the whole page, not just the hero.** Course/library indexes often carry
  completion state (checkmarks per lesson) worth reporting alongside the login.

- **A site's own anti-bot check silently resets a login form you filled — probe once, then hand off.**
  Amazon's sign-in is the canonical shape: the email field is `#ap_email_login` (not `#ap_email`), a
  programmatically assigned `.value` is cleared on the Continue click, and CDP `Input.insertText` does
  type the text but the submit still does not advance (the DOM carries a `Test: amzn-nv-fl` marker).
  Do not iterate on it: after ONE probe, navigate the user's real browser to the sign-in page, name the
  exact page waiting for them, and stop. Re-driving a credential form repeatedly risks a lockout and
  none of the attempts will pass. Verify the logged-in state afterwards before continuing whatever
  depended on it.
- **"Buy now with 1-Click" / "Place order" is a real charge, not a navigation.** Read the price and the
  format swatch off the live page first (`Kindle $14.99 Available instantly`) and quote it back; click
  only on the user's explicit go; then verify the order confirmation page / order id before reporting
  the purchase as done. A rendered buy box is not proof of an order, and the account greeting
  ("Hello, sign in" vs "Hello, <name>") tells you whether the session can even complete it.

## Report shape

Lead with the outcome ("already logged in, no password needed"), then: account
identifier found, the evidence line, and a table of what each page you walked
shows (one row per section — products, sales, payouts, library) with the real
numbers pulled from the AX tree. Close with a one-line note on what was NOT
needed and what remains unavailable to unattended runs (the automation browser's
missing session / 2FA). Attach the screenshot path from the last capture when the
user is likely to want to see it.
