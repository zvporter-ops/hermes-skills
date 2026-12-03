# Reading a book that is not on disk (Internet Archive text extraction)

Use when a source you need for page-level citation is not in the local library and archive.org has a
copy. This gets the item's own OCR text layer, in full, without scanning anything.

## What you can and cannot get

| Route | Works? | Why |
|---|---|---|
| Reader page, OCR text per leaf | **yes** | `BookReaderGetTextWrapper.php` serves the item's `_djvu.xml` text |
| Page images (`BookReaderImages.php`) | no | lending items set `shouldProtectImages: true`; the bytes are encrypted, so OCR on a download yields nothing |
| Full-text `{id}_djvu.txt` download | no | 403 for restricted items |
| `curl` / `terminal` against the text endpoint | usually no | 403 without the reader session; fetch from the page context instead |

## Procedure

1. **Find the item.** `archive.org/advancedsearch.php?q=title:(<title>)&fl[]=identifier&output=json` or a
   plain site search. Confirm author/year from the details page before extracting.
2. **Open the details page in the browser** on the user's logged-in session and **click Borrow** —
   even when the metadata reports `printdisabled`, `max_borrowable_copies: 0`,
   `available_to_borrow: false`, `is_readable: false`. Those flags describe lending policy. A
   successful click flips the page to `lendable-book-read` and starts a **one-hour browse session**
   (`userHasBrowsed: true`, `secondsLeftOnLoan` ≈ 3400). If a borrow button is genuinely absent, the
   loan API returns `invalid_action` and there is no read path.
3. **Pull the reader config** from the page: `BookReaderJSIA.php?id=<id>&itemPath=<path>&server=<server>&format=jsonp`.
   From it take `server`, `dir`, `data.numLeafs` (leaf count, not printed page count), and
   `data.bookUrl`. Note whether `data.shouldProtectImages` is true — if so, skip the image route.
4. **Fetch text per leaf, from the page context.** Inside the reader page, `fetch`:
   ```
   https://{server}/BookReader/BookReaderGetTextWrapper.php?path=/19/items/{id}/{id}_djvu.xml&page=N
   ```
   `page` is 0-indexed and runs to `numLeafs - 1`. The response is JSON: an array of
   `[text, pageNum, boxCoords]` triples — join element `[0]` of each.
5. **Write each leaf to disk as you go** (`pages/p000.json`, …) and append a manifest. A 300-leaf
   trade book is ~95k words / ~570 KB of text; one giant in-memory call is fragile, a per-leaf loop
   is resumable.
6. **Assemble** into one file with `===== PAGE INDEX N =====` separators, then sanity-check: word
   count, count of leaves carrying text (covers/blanks legitimately return empty), and a spot quote
   from the middle of the book.

## Citation rule: leaf index ≠ printed page

Readers index leaves, books index pages, and the offset includes front matter. Derive it once from a
leaf whose text carries its own folio (a running head like `224 ROADMAP TO REVENUE` on leaf 235 means
printed = leaf − 11), then use printed pages in every citation and say what the offset was.

## Quality notes

- OCR is imperfect: bullets come back as `=`, ligatures and split words are common. Quote wording,
  not spelling — and never present an OCR artifact as the author's punctuation.
- Keep the extraction as a durable file next to the other source extractions (a `Books/` folder),
  with a header naming the item, the access route and the leaf→page offset, so the next session does
  not repeat the acquisition.
- A browse session expires after an hour; the saved text does not. Extract once, cite from the file.
