---
name: browser-session-reuse
description: Use when a site needs the user's saved browser login.
version: 1.0.0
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
session cookie — without the agent ever handling the password.

## When to Use

- "Log into this using my keychain / saved password / Arc / Chrome."
- "X has my login" after a site hit a login wall in the automation browser.
- A member-only page must be opened or read and the user expects the agent to get
  past the wall.
- An unattended run needs to know whether a site is reachable with an existing
  session before it can be scheduled.

## Always-on rules

- **Never type, decrypt, print, or ask for a password, card, or 2FA code.** Not in
  chat, not in a tool call, not in a file. If credentials must enter a form, route
  them through `browser_vault` (masked prompt / fill by handle) or let the user's
  own browser autofill do it.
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
- `password_value` is encrypted (v10, per-browser "<Browser> Safe Storage"
  keychain item). Do not touch it.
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

### 5. Only if step 4 shows a login wall

- `browser_vault(action='list')` first; if the site is in the vault, use its fill
  path against the page the vault controls.
- Otherwise drive the user's browser's own autofill: focus the password field with
  `computer_use` and click the suggestion — the password never enters context.
- If the vault has no entry, say so and offer to save it (user types once in the
  masked prompt). Do not ask for the password in chat.

## Pitfalls

- **Do not quit or relaunch the user's browser with `--remote-debugging-port` to
  get CDP.** It kills their live tabs and, when an instance is already running,
  Chromium's singleton lock forwards the launch to that instance so the debug port
  never opens. Drive the running app with `computer_use` instead; only launch your
  own browser with a debug port when it is a profile you started.
- **Auth does not migrate between browsers.** Copying a cookie or `Login Data` DB
  from Arc into Brave/Chrome fails: each app encrypts with its own Safe Storage
  keychain item. "Log in with Arc's session" means driving Arc, not importing.
- **A rendered page is not proof of login.** Cached HTML can display while the
  session is dead. Confirm with member-only nav/avatar or a request that would
  otherwise redirect to `/login`.
- **`browser_vault` is a curated store, not a dump of the user's browser.** A site
  missing from the vault says nothing about whether the user has a saved password
  in Arc/Chrome — check the profile DBs before concluding the login is unavailable.
- **Check the whole page, not just the hero.** Course/library indexes often carry
  completion state (checkmarks per lesson) worth reporting alongside the login.

## Report shape

Lead with the outcome ("already logged in, no password needed"), then: account
identifier found, the evidence line, a short table of what the page shows, and a
one-line note on what was NOT needed / what remains unavailable to unattended runs.
