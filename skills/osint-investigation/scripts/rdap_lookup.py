#!/usr/bin/env python3
"""RDAP lookup for domain or IP with IANA-referral whois fallback.
Usage: rdap_lookup.py <domain|ip>
Output: JSON to stdout.
"""
import ipaddress
import json
import re
import subprocess
import sys
import urllib.request

UA = "Mozilla/5.0 (osint-investigation rdap_lookup)"
TIMEOUT = 15


def http_json(url):
    req = urllib.request.Request(url, headers={"Accept": "application/rdap+json", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def whois(args):
    try:
        out = subprocess.run(["whois"] + args, capture_output=True, text=True, timeout=25)
        return out.stdout + out.stderr
    except Exception as e:  # noqa: BLE001
        return ""


def whois_fields(text):
    keys = ["Domain Name", "Registry Domain ID", "Registrar", "Registrar URL", "Updated Date",
            "Creation Date", "Registry Expiry Date", "Registrant State/Province",
            "Registrant Country", "Domain Status", "Name Server", "NetName", "OrgName",
            "CIDR", "Country", "NetRange", "Organization"]
    out = {}
    for k in keys:
        vals = re.findall(r"(?im)^" + re.escape(k) + r"\s*:\s*(.+?)\s*$", text)
        if vals:
            out[k] = vals if len(vals) > 1 else vals[0]
    return out


def rdap_domain(domain):
    last = "no rdap record returned"
    for endpoint in (f"https://rdap.org/domain/{domain}",
                     f"https://rdap.dnsimple.com/v2/domain/{domain}"):
        try:
            d = http_json(endpoint)
            name = d.get("ldhName") or (d.get("domain") or {}).get("ldhName")
            if not name:
                continue
            events = {e.get("eventAction"): e.get("eventDate") for e in d.get("events", [])}
            registrar = None
            for ent in d.get("entities", []):
                if "registrar" in (ent.get("roles") or []):
                    for item in ent.get("vcardArray", [[], []])[1]:
                        if item and item[0] == "fn":
                            registrar = item[3]
            return {
                "source": endpoint,
                "ldhName": d.get("ldhName"),
                "status": d.get("status"),
                "registrar": registrar,
                "events": events,
                "nameservers": [n.get("ldhName") for n in d.get("nameservers", [])],
            }
        except Exception as e:  # noqa: BLE001
            last = f"{endpoint}: {e}"
    return {"error": last}


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "usage: rdap_lookup.py <domain|ip>"}))
        return 1
    target = sys.argv[1].strip().lower()
    result = {"target": target}

    try:
        ipaddress.ip_address(target)
        is_ip = True
    except ValueError:
        is_ip = False

    if is_ip:
        try:
            r = http_json(f"https://rdap.arin.net/registry/ip/{target}")
            ents = []
            for ent in r.get("entities", []):
                vc = (ent.get("vcardArray") or [[], []])[1]
                fn = next((i[3] for i in vc if i and i[0] == "fn"), None)
                ents.append({"handle": ent.get("handle"), "roles": ent.get("roles"), "fn": fn})
            result["rdap"] = {"name": r.get("name"), "handle": r.get("handle"),
                              "type": r.get("type"), "startAddress": r.get("startAddress"),
                              "endAddress": r.get("endAddress"), "country": r.get("country"),
                              "entities": ents}
            result["method"] = "rdap.arin.net"
        except Exception as e:  # noqa: BLE001
            result["rdap_error"] = str(e)
            result["whois"] = whois_fields(whois([target]))
            result["method"] = "whois"
        print(json.dumps(result, indent=2))
        return 0

    r = rdap_domain(target)
    if r.get("ldhName"):
        result["method"] = "rdap"
        result["rdap"] = r
        print(json.dumps(result, indent=2))
        return 0

    # Fallback: IANA referral -> registry whois
    raw = whois([target])
    ref = re.search(r"(?im)^refer:\s*(\S+)", raw)
    if ref:
        raw = whois(["-h", ref.group(1), target])
        result["method"] = f"whois -h {ref.group(1)}"
    else:
        result["method"] = "whois"
    result["rdap_error"] = r.get("error")
    result["fields"] = whois_fields(raw)
    result["raw_head"] = raw[:1500]
    print(json.dumps(result, indent=2)[:8000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
