# Saved-login decryption and fill (macOS Chromium family)

Purpose: use the login the user already saved in their own browser, without ever
putting the plaintext secret into chat, a file, or a log.

## What works, what does not

- **Works:** the browser's own `Login Data` sqlite plus the per-browser Safe Storage
  keychain item. This is the programmatic path on macOS.
- **Does not work:** iCloud Keychain. There is no scriptable API for it — nothing on the
  Mac exposes stored passwords to a shell or a Python process. Safari can autofill only
  through its UI. Do not build a plan around iCloud Keychain or Safari; route through the
  Chromium-family browser whose `Login Data` you can read.
- **Does not migrate:** each app encrypts with its own Safe Storage item, so a cookie jar or
  `Login Data` copied from Arc into Brave/Chrome does not decrypt there.

## The crypto

Blob layout in the `logins` table: `password_value = b"v10" + AES-128-CBC ciphertext`,
PKCS#7 padded, with the key derived from the Safe Storage password.

```bash
# 24-byte Safe Storage key (per browser: "Brave Safe Storage", "Chrome Safe Storage", ...)
security find-generic-password -w -s "Brave Safe Storage" -a "Brave"
```

- KDF: PBKDF2-HMAC-SHA1, salt `saltysalt`, **1003 iterations**, `dkLen=16`.
- IV: 16 spaces (`0x20` × 16).
- Cipher: AES-128-CBC.

Independent cross-check, which is what makes the result trustworthy — a self-referential
round-trip (encrypt with your code, decrypt with your code) proves nothing:

```bash
openssl enc -aes-128-cbc -K "$KEY_HEX" -iv "20202020202020202020202020202020"
openssl enc -d -aes-128-cbc -K "$KEY_HEX" -iv "20202020202020202020202020202020" < ciphertext
```

`openssl` decrypt of the same blob must equal what the script returns, byte for byte.
Reject `v11` blobs (app-bound encryption) explicitly rather than trying keys.

## The tool: `~/.hermes/scripts/cred_fill.py`

```bash
python3 ~/.hermes/scripts/cred_fill.py list                       # origin -> username only
python3 ~/.hermes/scripts/cred_fill.py check <substr>             # decrypt + masked proof
python3 ~/.hermes/scripts/cred_fill.py fill  <substr> <email-sel> <pass-sel> [submit-sel]
python3 ~/.hermes/scripts/cred_fill.py fill2 <substr> <email-sel> <continue-sel> <pass-sel> [submit-sel]
```

- `list` and `check` print usernames and a masked secret (`first char + ***`) — that masked
  line is the evidence to quote; never the plaintext.
- `fill` / `fill2` share one step path: `email -> (continue) -> pass -> (submit)`, each step
  either `focus`+`insertText` or `click`, with a settle sleep after a click. Arity is
  validated up front, so a missing selector fails with `needs N selectors` instead of an
  `IndexError`.
- `fill2` is for the two-page sign-in shape where the email page advances before the
  password field exists.
- The script refuses origins matching banks/payment processors unless `--allow-financial`.

## Reading the store directly (when you only need the account identifier)

```bash
cp "$HOME/Library/Application Support/BraveSoftware/Brave-Browser/Default/Login Data" "$SCRATCH/logins.db"
sqlite3 "$SCRATCH/logins.db" "select origin_url, username_value from logins where origin_url like '%<domain>%';"
```

Copy first — `database is locked` means the browser is running, and the live file must never
be opened in place. Check every profile dir (`Default`, `Profile 1`, …); the login is often
not in `Default`.

## Auditing the output for leaks

A stored password is frequently a substring of the stored **username** or of an **origin**
(`password` inside Google's `/signin/challenge/sl/password`, a username like `3530unit1`
whose digits are the password). So a leak test must subtract the identifiers the tool
legitimately prints before calling anything a leak: a secret counts only if it appears in
the output and is a substring of no stored origin or username. See
`self-verification-hygiene` for the general form of that predicate.
