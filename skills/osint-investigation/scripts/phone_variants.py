#!/usr/bin/env python3
"""Generate phone-number format variants for search pivots.
Usage: phone_variants.py <phone>
Output: JSON to stdout."""
import json
import re
import sys


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "usage: phone_variants.py <phone>"}))
        return 1
    raw = sys.argv[1]
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:
        cc, n10 = "1", digits
    elif len(digits) == 11 and digits.startswith("1"):
        cc, n10 = "1", digits[1:]
    else:
        print(json.dumps({"input": raw, "error": "not a 10 or 11-digit US number"}))
        return 0
    a, b, c = n10[:3], n10[3:6], n10[6:]
    variants = [
        "+" + cc + n10,
        f"+{cc} {a} {b} {c}",
        f"+{cc} ({a}) {b}-{c}",
        f"{a}-{b}-{c}",
        f"({a}) {b}-{c}",
        f"{a}.{b}.{c}",
        f"{a} {b} {c}",
        n10,
        f"{a}-{b}-{c}",
    ]
    seen, uniq = set(), []
    for v in variants:
        if v not in seen:
            seen.add(v)
            uniq.append(v)
    quoted = [f'"{v}"' for v in uniq]
    print(json.dumps({"input": raw, "e164": "+" + cc + n10, "digits10": n10,
                      "variants": uniq, "quoted": quoted}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
