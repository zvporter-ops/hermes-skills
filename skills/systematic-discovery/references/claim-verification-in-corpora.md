# Verifying a remembered claim against a local transcript corpus

Use when the user cites a specific claim ("<creator> said he made $X from <repo>", "she said the study found Y") and you must confirm it exists before answering.

## 1. Numeric forms

The remembered figure and the recorded figure rarely share a format. Grep all variants at once:

```bash
cd <corpus-dir> && grep -rniE '100[,.]?000|\$?100k|hundred thousand|100 grand' --include=*.md . | cut -c1-260
```

Filter out noise axes before reading the hits — `tokens|context|lines|plays|views|people|bots|requests|downloads|parameters|subscribers|words|bytes` — otherwise every "100,000 tokens" line buries the money line.

## 2. Claim verb + figure on one line

Money claims live in sentences with a verb. Scan for verb/figure co-occurrence:

```bash
for f in *.md; do echo "== $f"; grep -inoE ".{0,120}(made|earned|revenue|\$\s?[0-9][0-9,]*).{0,120}" "$f" | head -8; done
```

## 3. Windowed co-occurrence (topic noun + figure)

A hit only counts if the figure and the topic sit in the same neighbourhood:

```python
import re, glob
for f in sorted(glob.glob('*.md')):
    t = open(f, errors='ignore').read()
    for m in re.finditer(r'repo', t, re.I):
        seg = t[max(0, m.start()-350):m.start()+350]
        if re.search(r'\b100\b|100,000|\$100|hundred', seg, re.I):
            print('==', f); print('  ', seg.replace('\n', ' ')[:700])
```

Swap `repo` for whatever the topic noun is (`optimiz`, `github`, `quantiz`).

## 4. Catalogue sweep

List titles before declaring absence — transcripts are a subset of what the creator published:

```bash
ls *.md | sed 's/__.*//' | nl | sed -n '1,90p'
grep -inE 'money|optimiz|repo|business|earn' INDEX.md | cut -c1-220
```

## Reporting shape

1. State the searched scope (file count + directory) so the negative is auditable.
2. Give the closest genuine matches with the transcript's own words and the actual figure.
3. Name the gap: magnitude ($100 vs $100,000) and direction (cost vs income).
4. Offer the two or three candidate interpretations and ask for one identifier — do not pick one and assert it.

A claim that is absent from the corpus is a normal, reportable answer. Fabricating the attribution to satisfy the premise is the failure mode this procedure exists to prevent.
