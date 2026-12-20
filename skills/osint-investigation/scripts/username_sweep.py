#!/usr/bin/env python3
"""Cross-site username existence sweep with false-positive guards.
Usage: username_sweep.py <handle> [--json]
Output: JSON to stdout.
"""
import json
import re
import ssl
import sys
import urllib.error
import urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"

# not_found: substrings (lowercase) that mean the profile does not exist when status is 200
SITES = [
    {"site": "github", "url": "https://github.com/{u}", "not_found": []},
    {"site": "gitlab", "url": "https://gitlab.com/{u}", "not_found": ["Page Not Found"]},
    {"site": "keybase", "url": "https://keybase.io/{u}", "not_found": ["not found", "No such user"]},
    {"site": "reddit", "url": "https://www.reddit.com/user/{u}/about.json", "not_found": ["Not Found"], "json": True},
    {"site": "youtube", "url": "https://www.youtube.com/@{u}", "not_found": ["This page isn't available", "404 Not Found"]},
    {"site": "twitch", "url": "https://www.twitch.tv/{u}", "not_found": ["This channel does not exist"]},
    {"site": "pinterest", "url": "https://www.pinterest.com/{u}/", "not_found": []},
    {"site": "medium", "url": "https://medium.com/@{u}", "not_found": ["Out of nothing, something", "Not Found"]},
    {"site": "devto", "url": "https://dev.to/{u}", "not_found": ["not found"]},
    {"site": "hackernews", "url": "https://news.ycombinator.com/user?id={u}", "not_found": ["No such user"]},
    {"site": "soundcloud", "url": "https://soundcloud.com/{u}", "not_found": []},
    {"site": "steam", "url": "https://steamcommunity.com/id/{u}", "not_found": ["The specified profile could not be found"]},
    {"site": "substack", "url": "https://{u}.substack.com", "not_found": ["no such app", "site not found"]},
    {"site": "behance", "url": "https://www.behance.net/{u}", "not_found": []},
    {"site": "dribbble", "url": "https://dribbble.com/{u}", "not_found": []},
    {"site": "tumblr", "url": "https://{u}.tumblr.com", "not_found": ["doesn't exist", "not found"]},
    {"site": "aboutme", "url": "https://about.me/{u}", "not_found": []},
]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/json;q=0.9,*/*;q=0.8"})
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            return r.status, r.read(150000).decode("utf-8", "replace")
    except ssl.SSLCertVerificationError:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=12, context=ctx) as r:
            return r.status, r.read(150000).decode("utf-8", "replace")


def check(site, handle):
    url = site["url"].format(u=handle)
    try:
        status, body = fetch(url)
        body = body.lower()
    except urllib.error.HTTPError as e:
        status, body = e.code, ""
    except Exception as e:  # noqa: BLE001
        return {"site": site["site"], "url": url, "status": None, "verdict": "error", "note": str(e)[:120]}
    if status == 404:
        return {"site": site["site"], "url": url, "status": 404, "verdict": "not_found"}
    if status in (301, 302, 307, 308):
        return {"site": site["site"], "url": url, "status": status, "verdict": "redirect_check"}
    if status == 200:
        for marker in site["not_found"]:
            if marker.lower() in body:
                return {"site": site["site"], "url": url, "status": 200, "verdict": "not_found", "note": f"marker: {marker}"}
        if site.get("json") and '"is_employee"' not in body and '"name"' not in body:
            return {"site": site["site"], "url": url, "status": 200, "verdict": "unknown", "note": "json shape unexpected"}
        return {"site": site["site"], "url": url, "status": 200, "verdict": "found"}
    return {"site": site["site"], "url": url, "status": status, "verdict": "blocked_or_unknown"}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(json.dumps({"error": "usage: username_sweep.py <handle>"}))
        return 1
    handle = args[0].strip().lstrip("@")
    if not re.match(r"^[A-Za-z0-9._-]{1,64}$", handle):
        print(json.dumps({"error": "invalid handle"}))
        return 1
    rows = [check(s, handle) for s in SITES]
    found = [r["site"] for r in rows if r["verdict"] == "found"]
    print(json.dumps({"handle": handle, "checked": len(rows), "found": found, "results": rows}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
