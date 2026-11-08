# Gating generated HTML by rendered text

Use when N generated pages (landing concepts, mockups, templates) must satisfy copy
rules: an approved headline appears verbatim, banned claims are absent, no raw markup
leaks. The gate parses markup, so the parse itself is the instrument — most reds
indict the extractor, not the page.

## Scope: claims are copy, not geometry

- Scan **rendered text**: strip tags, comments, and `<script>`/`<style>` bodies.
- Scan **reader-visible attribute labels**: `alt`, `title`. A banned claim hidden in
  alt text is still a claim a screen reader and a hover tooltip expose.
- Do **not** scan presentation: inline `style` values, SVG geometry (`cx`, `cy`, `r`,
  `offset`, `width`), or `data-*` attributes. `radial-gradient(120% 80%)` and
  `<stop offset="55%">` are percentages but not claims; a gate that reads raw markup
  false-reds nearly every page carrying a gradient.
- Two scopes when a rule is absolute ("no external fetch"): a claim-scope scan for
  copy, plus a blunt raw-markup scan for tokens that must never appear at all
  (tracking pixels, remote URLs). Keep them as separate patterns with separate labels
  so a red says which scope fired.

## Text-node assembly

- Adjacent inline nodes concatenate with **no separator**: `<em>Your rules</em>.`
  renders `Your rules.` — join extracted chunks with `"".join`, never `" ".join`.
  A space-join fabricates `rules .` and rejects every page with inline emphasis
  before punctuation.
- `<br>` inside the extracted element is **whitespace**: append a space when it is
  seen inside the heading, or `machine.<br>Your rules.` normalizes to
  `machine.Your rules.` and false-reds poster typography.
- Normalize both sides before comparing to the approved string: casefold, collapse
  whitespace runs, unify dash variants.

## Ad-hoc probes must inherit the gate's extraction rules

A throwaway probe that pulls an element out of a generated page is a mini-gate, and it
false-reds on exactly the constructions the real gate already handles:

- **Strip comments before matching.** Generated pages carry their spec/brief in a
  leading HTML comment that *quotes the markup being searched* (`<h1>…</h1>`, the
  required sections, the verbatim copy). `<h1[^>]*>(.*?)</h1>` with `re.S` therefore
  matches inside the comment first and returns the whole brief as the "headline".
  Remove `<!--.*?-->` (or slice from `<body>`) before any element/attribute regex; a
  red produced without that step indicts the probe, not the page.
- **Assert against the source-of-truth copy file, not a typed literal.** Compare the
  extracted headline to the approved list in `copy.json`/`briefs.json` rather than a
  string typed from the conversation; a typed expectation goes stale the moment copy
  is revised and reports a page defect that does not exist.

## Fix the gate, not the artifact

For each red, decide which of the two it is:

| Symptom | Verdict | Action |
|---|---|---|
| Rendered text reads wrong to a human (run-together words, unbalanced tags, unapproved wording) | page defect | rewrite the page |
| Rendered text reads fine; only the gate's extraction is wrong | gate defect | fix extraction + add regression test |

Gate fixes are test-first: reproduce the offending construction in a fixture, watch the
test red, then fix. Name the test for the class (`headline_split_at_punctuation`,
`inline_style_percentage`, `svg_percentages`, `claim_hidden_in_alt_text`,
`headline_broken_with_br`) so a future session sees which traps are already covered.

## Calibrate with both polarities

Every claim pattern needs a **planted-bad** fixture it must catch and a **planted-good**
fixture it must pass. Tightening scope without the good fixture silently kills true
positives: a claim regex restricted to rendered text will miss a claim placed in alt
text unless that case is explicitly tested, and a percentage rule will keep red-flagging
SVG until a good SVG fixture pins it.

## Gate as the delegation contract

When pages are generated in parallel batches by subagents:

1. Give each worker the gate command as its own acceptance test — "run this on your
   batch, fix your own violations, report the count" — so defects are caught inside
   the worker's context, not the parent's.
2. Re-run the gate over the full corpus in the parent.
3. Split the violations into **file missing** (work incomplete) and **everything else**
   (defects), and report the two counts separately. Collapsing them makes 52 ungenerated
   files look like 56 defects and buries the four that matter.

## Structural checks worth keeping alongside the copy gate

- Tag balance per element type (`<div>` open/close counts) catches truncated writes.
- Void-element set handled explicitly so `<br>`/`<img>` do not register as unclosed.
- File size floor per page (a 400-byte page is a stub, not a concept).
- Screenshot existence per page — the gallery cannot cite a page it never rendered.
