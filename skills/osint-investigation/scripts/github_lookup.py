#!/usr/bin/env python3
"""GitHub account lookup via gh CLI (if authenticated) or public REST API.
Usage: github_lookup.py <login>
Output: JSON to stdout."""
import json
import shutil
import subprocess
import sys
import urllib.request

UA = {"User-Agent": "osint-investigation", "Accept": "application/vnd.github+json"}


def gh_api(path):
    p = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=20)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip()[:300])
    return json.loads(p.stdout)


def http_api(path):
    req = urllib.request.Request("https://api.github.com" + path, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def api(path):
    if shutil.which("gh"):
        try:
            return gh_api(path), "gh"
        except Exception:  # noqa: BLE001
            pass
    return http_api(path), "public-api"


def slim_user(u):
    return {k: u.get(k) for k in ("login", "name", "company", "blog", "location", "bio",
                                  "twitter_username", "public_repos", "followers",
                                  "created_at", "updated_at", "avatar_url")}


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "usage: github_lookup.py <login>"}))
        return 1
    login = sys.argv[1].strip()
    out = {"login": login}
    try:
        u, via = api(f"/users/{login}")
        out["method"] = via
        out["user"] = slim_user(u)
        try:
            repos, _ = api(f"/users/{login}/repos?per_page=15&sort=updated")
            out["recent_repos"] = [{"name": r.get("name"), "description": r.get("description"),
                                    "stars": r.get("stargazers_count"), "fork": r.get("fork"),
                                    "updated_at": r.get("updated_at")} for r in repos]
        except Exception as e:  # noqa: BLE001
            out["repos_error"] = str(e)[:200]
        try:
            orgs, _ = api(f"/users/{login}/orgs")
            out["orgs"] = [o.get("login") for o in orgs]
        except Exception as e:  # noqa: BLE001
            out["orgs_error"] = str(e)[:200]
    except Exception as e:  # noqa: BLE001
        out["error"] = str(e)[:400]
    print(json.dumps(out, indent=2)[:6000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
