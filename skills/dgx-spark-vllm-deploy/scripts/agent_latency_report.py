#!/usr/bin/env python3
"""Report Hermes -> local-model call latency, to separate queue wait from decode.

Parses ~/.hermes/logs/agent.log lines of the form:

  API call #12: model=M provider=custom in=100336 out=213 total=100549 latency=69.6s cache=98304/101300 (97%) id=chatcmpl-...

Usage:
  python3 agent_latency_report.py [--hours 2] [--log ~/.hermes/logs/agent.log] [--top 8]

Why: a slow turn is usually many queued calls, not one slow call. Read the
p90 and the input sizes of the slow calls before proposing a fix -- large
contexts hold the KV pool and block other streams (see references/
concurrency-and-queueing.md).
"""

import argparse
import datetime as dt
import os
import re
import statistics
from collections import defaultdict

LINE = re.compile(
    r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}) INFO \[([\w-]+)\].*"
    r"API call #(\d+): model=(\S+) provider=(\S+) in=(\d+) out=(\d+) "
    r"total=\d+ latency=([\d.]+)s(?: cache=(\d+)/(\d+))?"
)


def parse(path, since):
    rows = []
    with open(path, errors="ignore") as fh:
        for line in fh:
            m = LINE.match(line)
            if not m:
                continue
            ts = dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S,%f")
            if ts < since:
                continue
            rows.append(
                dict(
                    ts=ts,
                    session=m.group(2),
                    call=int(m.group(3)),
                    model=m.group(4),
                    inp=int(m.group(6)),
                    out=int(m.group(7)),
                    latency=float(m.group(8)),
                    cached=int(m.group(9)) if m.group(9) else None,
                )
            )
    return rows


def pct(values, p):
    values = sorted(values)
    idx = max(0, min(len(values) - 1, int(round(p * len(values))) - 1))
    return values[idx]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=2.0)
    ap.add_argument("--log", default=os.path.expanduser("~/.hermes/logs/agent.log"))
    ap.add_argument("--top", type=int, default=8)
    args = ap.parse_args()

    since = dt.datetime.now() - dt.timedelta(hours=args.hours)
    rows = parse(args.log, since)
    if not rows:
        print("No API call lines in the last %.1f h from %s" % (args.hours, args.log))
        print("If the turn ran on a fallback/cloud provider, its lines look different -- check")
        print("`grep -iE 'fallback|model changed' %s | tail`." % args.log)
        return

    lat = [r["latency"] for r in rows]
    print("calls=%d  median=%.0fs  p90=%.0fs  max=%.0fs  total_model_time=%.1f min"
          % (len(rows), statistics.median(lat), pct(lat, 0.90), max(lat), sum(lat) / 60))

    print("\nBy input size (big inputs hold the KV pool):")
    for lo, hi, label in ((0, 40_000, "<=40k"), (40_000, 80_000, "40-80k"),
                          (80_000, 200_000, ">80k"), (200_000, 10**9, ">200k")):
        b = [r["latency"] for r in rows if lo < r["inp"] <= hi]
        if b:
            print("  %-6s n=%-3d median=%3.0fs max=%4.0fs" % (label, len(b), statistics.median(b), max(b)))

    print("\nPer session:")
    by_sess = defaultdict(list)
    for r in rows:
        by_sess[r["session"]].append(r["latency"])
    for sess, vals in sorted(by_sess.items(), key=lambda kv: -sum(kv[1])):
        print("  %-22s calls=%-3d model_time=%.1f min" % (sess[:22], len(vals), sum(vals) / 60))

    print("\nSlowest calls:")
    for r in sorted(rows, key=lambda r: -r["latency"])[: args.top]:
        cache = ""
        if r["cached"] is not None and r["inp"]:
            cache = " cache=%d%%" % (100 * r["cached"] // r["inp"])
        print("  %s sess=%-8s in=%-7d out=%-5d lat=%6.0fs%s"
              % (r["ts"].strftime("%H:%M:%S"), r["session"][:8], r["inp"], r["out"], r["latency"], cache))

    slow = [r for r in rows if r["latency"] >= 60]
    if slow:
        worst = max(slow, key=lambda r: r["latency"])
        approx_decode = worst["out"] / 28.0  # ~28 tok/s per stream at 4-stream load
        print("\nWorst call: %.0fs for %d output tokens (~%.0fs decode at ~28 tok/s/stream)"
              " -> ~%.0fs is queue/prefill."
              % (worst["latency"], worst["out"], approx_decode, worst["latency"] - approx_decode))
        print("Cross-check with: ssh spark 'docker logs -t <container> | grep -E \"POST /v1/chat|done chatcmpl\"'")


if __name__ == "__main__":
    main()
