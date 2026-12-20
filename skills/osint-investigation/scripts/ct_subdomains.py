#!/usr/bin/env python3
"""Certificate-transparency subdomain pull.
Primary: crt.sh JSON (retries). Fallback: certspotter API.
Usage: ct_subdomains.py <domain>
Output: JSON to stdout."""
import json
import sys
import time
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (osint-investigation)"


def fetch(url, timeout=45):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def from_crtsh(domain):
    url = "https://crt.sh/?q=" + urllib.parse.quote("%25." + domain) + "&output=json"
    data = fetch(url)
    names = set()
    for row in data:
        for part in (row.get("name_value") or "").split("\n"):
            part = part.strip().lower().lstrip("*.")
            if part:
                names.add(part)
    return names, url


def from_certspotter(domain):
    url = "https://api.certspotter.com/v1/issuances?domain=" + urllib.parse.quote(domain) + \
          "&include_subdomains=true&expand=dns_names"
    data = fetch(url, timeout=30)
    names = set()
    for row in data:
        for name in row.get("dns_names") or []:
            name = name.strip().lower().lstrip("*.")
            if name:
                names.add(name)
    return names, url


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "usage: ct_subdomains.py <domain>"}))
        return 1
    domain = sys.argv[1].strip().lower()
    errors = []
    for attempt in (1, 2, 3):
        try:
            names, src = from_crtsh(domain)
            print(json.dumps({"domain": domain, "source": src, "count": len(names),
                              "subdomains": sorted(names)}, indent=2))
            return 0
        except Exception as e:  # noqa: BLE001
            errors.append(f"crt.sh attempt {attempt}: {e}")
            time.sleep(4 * attempt)
    try:
        names, src = from_certspotter(domain)
        print(json.dumps({"domain": domain, "source": src, "count": len(names),
                          "subdomains": sorted(names), "note": "crt.sh failed; certspotter fallback"}, indent=2))
        return 0
    except Exception as e:  # noqa: BLE001
        errors.append(f"certspotter: {e}")
    print(json.dumps({"domain": domain, "error": errors}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
