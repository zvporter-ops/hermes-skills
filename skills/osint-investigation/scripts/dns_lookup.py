#!/usr/bin/env python3
"""DNS record sweep. Usage: dns_lookup.py <domain>
Output: JSON to stdout."""
import json
import subprocess
import sys

TYPES = ["A", "AAAA", "MX", "TXT", "NS", "CNAME", "SOA"]


def dig(qtype, name):
    try:
        p = subprocess.run(["dig", "+short", qtype, name], capture_output=True, text=True, timeout=10)
        lines = [ln.strip() for ln in p.stdout.splitlines() if ln.strip()]
        return lines
    except Exception as e:  # noqa: BLE001
        return [f"ERROR: {e}"]


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "usage: dns_lookup.py <domain>"}))
        return 1
    d = sys.argv[1].strip().lower()
    out = {"domain": d, "records": {}}
    for t in TYPES:
        out["records"][t] = dig(t, d)
    out["records"]["DMARC"] = dig("TXT", "_dmarc." + d)
    txt = " ".join(out["records"].get("TXT", []))
    out["spf_present"] = "v=spf1" in txt
    out["dmarc_present"] = bool(out["records"]["DMARC"])
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
