# Getting the Full Text of a Book the User Doesn't Own

Use when a task requires reading a commercial book as a primary source (cross-analysis,
page-cited outline, framework extraction) and no local copy exists. Work the ladder top-down;
stop at the first rung that actually yields text. Never present secondary material (publisher
copy, reviews, summaries) as if it were the book.

## Rung 1 — Internet Archive

A search hit is not access. The item page will happily show a cover and a Borrow button while
the item is unreadable. Read the **reader's own bootstrap / lending config** with the user's
session active and check these fields:

| Field | Meaning |
|---|---|
| `is_lendable` | whether lending is enabled at all |
| `isPrintDisabledOnly` | true = restricted to the print-disabled collection; a standard account can never open it |
| `max_lendable_copies` / `max_browsable_copies` / `max_borrowable_copies` | all `0` = nothing available to anyone |
| `available_to_browse` / `available_to_borrow` | the operative flags |
| `userHasBrowsed` | whether the session already holds a session |

Two distinct states, easy to confuse:

- **Browsable**: clicking Borrow starts a **one-hour browse session** (not a full loan). Full text
  is readable while it lasts. Pull everything immediately — it expires.
- **Print-disabled-only**: every copy count is `0`, `available_to_browse: false`, and the button
  reads "Borrow Unavailable." There is no session to start. This is a dead end, not a login problem —
  say so instead of retrying the login.

**Login**: the vault holds no Internet Archive credential. Drive the user's own browser
(`browser_exec(..., local=true)`) and have them log in themselves; never guess credentials.

**Getting the text once a session is live.** Read through the reader's *own text channel*, not by
OCR-ing page images — lending page images come back encrypted/DRM-protected, so OCR on downloads
yields garbage. Procedure:

1. Open the item in the reader and capture the reader's network requests; it fetches page text from
   the item's full-text service on its own server (a `fulltext/inside.php`-style endpoint taking
   `item_id`, `doc`, `path`, and a page or query parameter).
2. Export the session cookies from the browser (`browser_cdp('Network.getAllCookies')`) and reuse
   them in a scripted fetch loop — one request per page.
3. Throttle, and **append each page to a file as you go**. A long pull will hit a timeout; incremental
   writes mean the timeout costs one page, not the whole book.
4. Report what you actually got: page count and word count, so the coverage claim is checkable.

## Rung 2 — Library ebook (Libby / OverDrive)

When IA has only a print-disabled copy, the same title is often available to borrow through the
user's public library. Check `overdrive.com/media/<id>`; the listing names the libraries that hold
it. If the user holds a library card, have them log into `libbyapp.com` in the browser, borrow the
title, and read it there. Libby's web reader paginates — walk the pages and extract `innerText` per
page into a file, same incremental pattern.

This is usually the fastest legitimate route to a full read, so check it *before* settling for
fragments.

## Rung 3 — Purchase or the user's own copy

Kindle / Google Play / publisher ebook, or a scan or photos of a physical copy. Ask for the file at
`~/Documents/TWR/Books/` (the user's working library) so later sessions find it.

## Rung 4 — Google Books snippet harvest (partial, label it)

When nothing above is available, Google Books search-inside still returns short fragments for many
titles even when no page preview exists. It reconstructs **architecture and named concepts**, not
arguments.

```python
# books.google.com/books?id=<volume-id>&q="<term>"
for q in terms:
    goto_url(f"https://books.google.com/books?id={vid}&q=%22{q.replace(' ','+')}%22")
    wait_for_load(); time.sleep(4)          # results are client-rendered; fetch() won't do it
    out[q] = js("(() => document.body.innerText)()")
```

- Query the framework's vocabulary, then run structural probes — `"CHAPTER"`, `"BOOK ONE"`,
  `"BOOK TWO"`, chapter-title guesses — to rebuild the table of contents from the snippets.
- Each result block starts at `Showing N results in this book`; snippets are ~20–40 words and each
  is followed by `No preview available for this page`, which means snippet-only, not a broken load.
- Twenty-odd queries yield roughly 40 fragments — enough for a concept map, not for a chapter.
- Save the raw harvest to a file and cite its path in the deliverable.

**Do not** fall back to pirate aggregators that surface in search results (vdoc.pub, pdfcoffee,
"full PDF" mirrors). The user wants verifiable sourcing, and a pirated mirror is neither citable
nor legitimate.

## Labeling rules for the deliverable

Whatever rung you land on, the sourcing note must state, in this order:

1. **What was attempted and why it failed** — the specific access fields, not "couldn't access it."
2. **What the document is actually built from** — snippet harvest (with query count and fragment
   count), publisher copy, reviews. Grade primary vs secondary explicitly.
3. **A confidence statement scoped to the layer** — architecture and named concepts solid, detail
   absent, no page-level arguments, no worked examples.
4. **The concrete upgrade path** — which rung would turn this into a full read, and what the user
   has to do (log into Libby, buy the ebook, scan the copy).

A document that reads as authoritative while resting on snippets is the failure mode this whole
file exists to prevent.
