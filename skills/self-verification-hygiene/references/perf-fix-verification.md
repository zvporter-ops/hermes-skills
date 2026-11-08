# Verifying a hot-path regex / performance fix

Use when the defect is "this pattern burned CPU / froze the process" and the fix is a rewritten
quantifier, character class, or matcher rule. The trap: a timing-only check passes for a fix that
silently changed what matches, and a naive "old pattern" control passes because it never reproduced
the hang. Five checks, in this order, each cheap:

## 0. Shape — the fix is the shape you intended

```python
py_compile.compile("<module>.py", doraise=True)          # module still parses
assert "(?:" not in gap and "|" not in gap               # no alternation left under the star
assert re.fullmatch(r"\[\^[^\]]*\]\{0,\d+\}", gap)      # one bounded class
assert re.search(gap, "a\nb")                            # newlines still allowed
```

A bounded class must keep accepting newlines — narrowing `[^.!?;:\n\r]` to `[^.!?;:]` is the
intended change; dropping `\n` from an allow-list that previously included it is not.

## 1. Equivalence — old and new accept the same ordinary input

```python
old, new = re.compile(r"(?:[^.!?;:\n\r]|\s)*"), re.compile(gap)
for s in [" ", "-", "  \n  ", "really ", "a b c d e", "\n\n", "\t"]:
    assert old.fullmatch(s) and new.fullmatch(s)
```

This bounds the blast radius: the only intentional narrowing is the new length cap, and that is
covered by check 2, not here.

## 2. Semantics — per-rule TRUE *and* FALSE cases through the real entry point

Drive the production function (`matcher._rule_hits(rule, text)`), not a copy of the pattern, with an
expected boolean per case. Include at least one FALSE that must not fire — a phrase whose trigger
word appears in a different sentence, e.g. "I do not want to be long. Brief me later, after lunch."
must stay silent. A bounded quantifier's characteristic regression is over-matching; timing evidence
will never surface it.

## 3. Real-payload timing — the actual payload, printed in ms

```python
poison = open("<scratch>/poison_msg.txt").read()
t0 = time.time(); matcher.match_prompt(poison, policy, skills_dir); dt = time.time() - t0
print(f"{len(poison)} chars in {dt*1000:.0f}ms")
```

Keep the payload as a stable scratch file so re-runs are comparable. Run the whole verifier with the
same interpreter the production path uses (glob the tools python, e.g.
`ls -d ~/.hermes/tools/python-3.14.9*/bin/python3 | head -1`) — a green from a different runtime
measures the probe's environment, not the code's.

## 4. Negative control — rebuild the OLD construction and require it to hang

Never in-process: a control that reproduces a multi-minute freeze must be killed by a timeout.

```python
probe = (
    "import re, sys\n"
    "sys.path.insert(0, '<dir>')\n"
    "import matcher\n"
    "policy = matcher.load_policy('<policy.json>')\n"
    "OLD_GAP = r'(?:[^.!?;:\\n\\r]|\\s)*'\n"
    "alts = []\n"
    "for rule in policy['rules']:\n"
    "    for phrase in rule.get('triggers') or []:\n"
    "        toks = [re.escape(t) for t in str(phrase).split()]\n"
    "        if toks:\n"
    "            alts.append(r'\\b' + OLD_GAP.join(toks) + r'\\b')\n"
    "    alts += ['(?:%s)' % p for p in rule.get('regexes') or []]\n"
    "re.compile('|'.join(alts), re.I).search(open('<scratch>/poison_msg.txt').read())\n"
)
try:
    subprocess.run([sys.executable, "-c", probe], timeout=5)
    fail("old pattern did not hang — bug not reproduced")
except subprocess.TimeoutExpired:
    pass  # the original freeze, reproduced
```

Rebuild the full alternation with the old constant substituted in. A simplified control
(`search('be' + payload)`) finds the target token and returns in milliseconds, so it reports "not
reproduced" against code that really did freeze — the control, not the fix, is then wrong.

## Reporting the result

State it as: `ad-hoc green, N/N`, the negative control's verdict ("old pattern hung >5s"), the fixed
path's measured time, and the boundary — what the checks cannot prove from here (for a plugin
constant, that the live process picked up the new value: it needs a restart outside the gateway).
Never call this `suite green`; a hot-path module in a plugin drop has no suite.

## Patterns to audit while you are in there

- `(?:[^...]|\s)*` — a space matches both branches, so every space doubles the backtracking paths.
- `(\w+\s*)+` and `(.*)*` — nested unbounded quantifiers.
- Any alternation under a `*` whose branches overlap: replace with one character class and bound it.
