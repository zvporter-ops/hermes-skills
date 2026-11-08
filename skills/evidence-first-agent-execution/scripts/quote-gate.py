#!/usr/bin/env python3
"""Quote-grounding gate: every double-quoted span >=14 chars in a markdown artifact must
appear verbatim (under whitespace + ** collapse) in the cited primary source.

Why this shape exists:
- naive re.findall(r'"[^"\n]+"') pairs a closing mark with the *next* opening mark, so it
  harvests the prose BETWEEN two quotes and reports your own analysis as fabricated.
  Scan quotes in pairs from the first mark instead.
- do not collect '...' single-quote spans: every apostrophed word becomes a "quote".
- do not strip punctuation/apostrophes from either side before comparing -- that is what makes
  a verbatim quote report as missing. Normalize only runs of whitespace and ** emphasis.
- case-sensitive. A case-insensitive count ("how many times does X occur") sweeps up prose and
  produces numbers nobody measured.
- the source argument is always the PRIMARY capture. Never point this at a derived copy of your
  own artifact: agreeing with a downstream copy is circular.

Usage:  python3 quote-gate.py <artifact.md>... <primary-source.md>
Exit 1 on any ungrounded span. Print the span, do not silently drop it.
"""
import re, sys
from pathlib import Path

def norm(t):
    return re.sub(r'\s+', ' ', re.sub(r'\*+', '', t)).strip()

def quotes(text):
    """Return only properly paired "..." spans, scanning left to right from the first mark."""
    out, pos = [], 0
    while True:
        o = text.find('"', pos)
        if o < 0:
            return out
        c = text.find('"', o + 1)
        if c < 0:
            return out                       # unterminated tail: not a quote
        span = text[o + 1:c]
        if '\n' not in span and len(span) >= 14:
            out.append(span)
        pos = c + 1                           # next quote starts AFTER this closer

def main():
    *arts, primary = sys.argv[1:]
    src = norm(Path(primary).read_text())
    bad = [(a, q) for a in arts for q in quotes(Path(a).read_text())
           if norm(q) not in src]
    for a, q in bad:
        print(f'UNgrounded  {Path(a).name}:  {q!r}')
    print(f'{sum(len(quotes(Path(a).read_text())) for a in arts)} spans checked, {len(bad)} ungrounded')
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(main())
