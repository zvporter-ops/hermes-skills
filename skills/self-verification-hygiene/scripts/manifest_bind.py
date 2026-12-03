#!/usr/bin/env python3
"""Bind a previous green run to the bytes on disk now.

Use when a re-verification demand fires on files that were already verified in
the same session: instead of re-running the whole suite (which resets the
evidence rather than confirming it), prove the tree under audit is the tree
that passed.

  python3 scripts/manifest_bind.py /path/to/repo \
      rel/path/a.py rel/path/b.md ...

Prints:
  MANIFEST: <12-hex>     digest over (relpath + sha256(bytes)[:12]) in sorted order
  head / porcelain / diff-rc

Exit 0 when the repo is clean at its commit; the caller compares MANIFEST to the
value recorded by the earlier green run. A digest mismatch means the tree moved
and a real re-run IS owed -- do not hand-wave it.

Keep the digest OUT of the verifier's own changed-path set, or the harness will
flag the probe it just asked you to write and demand a fresh run forever.
"""
import hashlib
import pathlib
import subprocess
import sys


def manifest(root: pathlib.Path, rels: list[str]) -> tuple[str, list[str]]:
    digest = hashlib.sha256()
    missing = []
    for rel in sorted(rels):
        path = root / rel
        if not path.is_file():
            missing.append(rel)
            continue
        digest.update(rel.encode() + hashlib.sha256(path.read_bytes()).hexdigest()[:12].encode())
    return digest.hexdigest()[:12], missing


def git(repo: pathlib.Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True)


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    repo = pathlib.Path(argv[1]).resolve()
    rels = argv[2:]

    digest, missing = manifest(repo, rels)
    print(f"MANIFEST: {digest}")
    if missing:
        print(f"FAIL missing paths ({len(missing)}): {missing}")
        return 1

    head = git(repo, "rev-parse", "--short", "HEAD").stdout.strip()
    dirty = git(repo, "status", "--porcelain").stdout.strip()
    diff_rc = git(repo, "diff", "--quiet", "HEAD").returncode
    clean = not dirty and diff_rc == 0
    print(f"{'PASS' if clean else 'FAIL'} working tree is the commit  "
          f"head={head} dirty={len(dirty.splitlines())} diff_rc={diff_rc}")
    print("Compare MANIFEST against the passing run's value; equal => that run still stands.")
    return 0 if clean else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
