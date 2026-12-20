#!/usr/bin/env python3
"""CourtListener search (RECAP dockets/opinions) without requiring an API key.
Usage: courtlistener_search.py <query> [--type r|o|p|oa] [--limit N]
Output: JSON to stdout.

Uses the public REST API when COURTLISTENER_API_TOKEN is set (best); otherwise
scrapes the public search page HTML.
"""
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124 Safari/537.36"
BASE = "https://www.courtlistener.com"


def api_search(q, typ, limit):
    token = os.environ.get("COURTLISTENER_API_TOKEN", "").strip()
    url = BASE + "/api/rest/v4/search/?" + urllib.parse.urlencode({"q": q, "type": typ})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json",
                                                  "Authorization": f"Token {token}"})
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    rows = []
    for item in (d.get("results") or [])[:limit]:
        rows.append({
            "title": item.get("caseName") or item.get("case_name") or item.get("caseNameFull"),
            "docket_number": item.get("docketNumber") or item.get("docket_number"),
            "date_filed": item.get("dateFiled") or item.get("date_filed"),
            "url": BASE + (item.get("absolute_url") or ""),
            "court": item.get("court"),
            "judge": item.get("assignedTo") or item.get("assigned_to"),
        })
    return {"source": "api", "total": d.get("count"), "results": rows}


def html_search(q, typ, limit):
    url = BASE + "/?" + urllib.parse.urlencode({"q": q, "type": typ})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=25) as r:
        page = r.read().decode("utf-8", "replace")
    m = re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
    title = html.unescape(m.group(1).strip()) if m else ""
    total = None
    tm = re.search(r"([\d,]+)\s+Results", title)
    if tm:
        total = int(tm.group(1).replace(",", ""))
    arts = re.findall(r"<article>.*?</article>", page, re.S)
    rows = []
    for a in arts[:limit]:
        hm = re.search(r'<a href="([^"]+)"[^>]*>(.*?)</a>', a, re.S)
        if not hm:
            continue
        link = hm.group(1)
        raw_title = re.sub(r"<[^>]+>", "", hm.group(2))
        raw_title = html.unescape(re.sub(r"\s+", " ", raw_title)).strip()
        def meta(label):
            mm = re.search(re.escape(label) + r":</span>\s*<span[^>]*>\s*([^<]+)", a)
            if mm:
                return html.unescape(re.sub(r"\s+", " ", mm.group(1))).strip()
            mm = re.search(r'<time[^>]*datetime="([^"]+)"', a)
            return mm.group(1) if mm and label == "Date Filed" else None
        rows.append({
            "title": raw_title,
            "docket_number": meta("Docket Number"),
            "date_filed": meta("Date Filed"),
            "courthouse": meta("Courthouse"),
            "judge": meta("Assigned To") or meta("Judge"),
            "url": (BASE + link) if link.startswith("/") else link,
        })
    return {"source": "html", "total": total, "results": rows}


def main():
    args = sys.argv[1:]
    if not args:
        print(json.dumps({"error": "usage: courtlistener_search.py <query> [--type r|o|p|oa] [--limit N]"}))
        return 1
    q = args[0]
    typ = "r"
    limit = 10
    if "--type" in args:
        typ = args[args.index("--type") + 1]
    if "--limit" in args:
        limit = int(args[args.index("--limit") + 1])
    out = {"query": q, "type": typ}
    if os.environ.get("COURTLISTENER_API_TOKEN", "").strip():
        try:
            out.update(api_search(q, typ, limit))
            print(json.dumps(out, indent=2))
            return 0
        except Exception as e:  # noqa: BLE001
            out["api_error"] = str(e)[:200]
    try:
        out.update(html_search(q, typ, limit))
    except Exception as e:  # noqa: BLE001
        out["error"] = str(e)[:300]
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
