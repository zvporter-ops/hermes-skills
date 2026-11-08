#!/usr/bin/env python3
"""Skill-library audit: dormancy + zero-use + per-turn index cost + live references.

Usage: python3 skill_audit.py [skills_dir]   (default ~/.hermes/skills)

Cross-references progressive-skill usage telemetry against live SKILL.md dirs.
Run BEFORE purging: a skill with zero recorded uses is dead weight; one with a
high count that is dormant may still be a config dump worth keeping. Always also
check the cron/scripts reference section below before archiving a name.
"""
import json, os, time

HOME = os.path.expanduser("~")
import sys
SKILLS = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/.hermes/skills")
USAGE = os.path.expanduser(f"{HOME}/.hermes/plugins/progressive-skill/usage.json")
SKIP_DIRS = {"chromium-profile", "output", ".archive"}

live = {}            # name -> dir
desc_cost = 0
for root, dirs, files in os.walk(SKILLS):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not os.path.islink(os.path.join(root, d))]
    if "SKILL.md" in files:
        p = os.path.join(root, "SKILL.md")
        name = os.path.basename(root)
        live[name] = root
        for line in open(p, errors="ignore"):
            if line.startswith("description:"):
                desc_cost += len(line.strip()) - 13
                break

usage = {}
if os.path.exists(USAGE):
    usage = json.load(open(USAGE))

now = time.time()
dormant, zero = [], []
for name in live:
    if name in usage:
        v = usage[name]
        age = (now - v["last_used"]) / 86400
        if age > 30:
            dormant.append((round(age, 1), v["count"], name))
    else:
        zero.append(name)

dormant.sort(reverse=True)
print(f"=== DORMANT >30d ({len(dormant)}) — check for live functional duplicates first ===")
for age, cnt, name in dormant:
    print(f"  {name:50s} last={age:6.1f}d uses={cnt}")
print(f"\n=== ZERO recorded use ({len(zero)}) — prime purge candidates ===")
for z in sorted(zero):
    print("  " + z)
print(f"\nPer-turn index cost: ~{desc_cost // 4} tokens across {len(live)} live skills")

# Reference check: purging a name that a cron job or script pins by name breaks it silently.
print("\n=== cron/ + scripts/ references to zero-use skills (must rewire before archiving) ===")
roots = [f"{HOME}/.hermes/scripts", f"{HOME}/.hermes/cron"]
hits = {}
targets = []
for d in roots:
    for root, dirs, files in os.walk(d):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not os.path.islink(os.path.join(root, x))]
        for f in files:
            p = os.path.join(root, f)
            try:
                if os.path.getsize(p) < 2_000_000:
                    targets.append(p)
            except OSError:
                pass
for p in targets:
    try:
        text = open(p, errors="ignore").read()
    except Exception:
        continue
    for s in zero + [n for _, _, n in dormant]:
        if s in text:
            hits.setdefault(s, []).append(p.replace(HOME + "/", ""))
print(hits if hits else "  NONE — safe to archive")
