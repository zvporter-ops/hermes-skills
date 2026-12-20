#!/usr/bin/env python3
"""Texas Comptroller franchise-tax entity name search (public JSON endpoint).
Usage: texas_entity_lookup.py <name>
Output: JSON to stdout.

The public page calls https://comptroller.texas.gov/data-search/franchise-tax?name=...
Search is prefix-only: 'MICHAEL COLE' will not find 'LAW OFFICE OF MICHAEL COLE',
so this script also tries common business prefixes.
"""
import json
import sys
import urllib.parse
import urllib.request

ENDPOINT = "https://comptroller.texas.gov/data-search/franchise-tax"
PREFIXES = ["", "LAW OFFICE OF ", "LAW OFFICES OF ", "THE LAW OFFICE OF ", "THE "]


def query(name):
    url = ENDPOINT + "?name=" + urllib.parse.quote(name)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (osint-investigation)",
                                                  "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        return {"variant": name, "success": False, "error": str(e)[:200]}
    out = {"variant": name, "success": bool(data.get("success")),
           "count": data.get("count"), "results": data.get("data") or []}
    if not data.get("success"):
        out["error"] = data.get("error")
    return out


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "usage: texas_entity_lookup.py <name>"}))
        return 1
    base = sys.argv[1].strip().upper()
    seen = {}
    runs = []
    for p in PREFIXES:
        variant = p + base if p else base
        if any(r.get("variant") == variant for r in runs):
            continue
        r = query(variant)
        runs.append(r)
        for row in r.get("results", []):
            tid = row.get("taxpayerId")
            if tid and tid not in seen:
                seen[tid] = {"name": row.get("name"), "taxpayerId": tid,
                             "mailingAddressZip": row.get("mailingAddressZip"),
                             "matched_query": variant}
    print(json.dumps({"base": base, "endpoint": ENDPOINT, "unique_entities": len(seen),
                      "entities": list(seen.values()), "queries": runs}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
