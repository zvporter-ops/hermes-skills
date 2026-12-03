# Syncing installed skills from a local source repo

When the user keeps a git repo of skill sources (e.g. `Documents/AI_Dev/github-repos/hermes-skills/skills/<name>`) and copies them into `~/.hermes/skills/<category>/<name>`, the copies drift stale silently — the repo advances, the installed copy does not, and nothing warns.

Do NOT fix this by symlinking the repo into `~/.hermes/skills` — symlinked skill dirs are invisible to Hermes discovery (see SKILL.md §3). The fix is a re-sync pass:

1. Map each repo skill to its installed location:
   `find ~/.hermes/skills -maxdepth 3 -name <name> -type d`
   (check `.archive/` too, but do not touch archived copies without asking).
2. Diff repo vs installed: `diff -rq <repo>/skills/<name> <installed>`.
   Expect three kinds of hits: files only in the installed copy (local edits/additions), files only in the repo (upstream added), and differing files (usually upstream newer — check mtimes with `stat -f '%Sm'`).
3. Before overwriting an installed copy, fold any local-only content back into the repo and commit it — otherwise re-copying destroys it.
4. Re-copy with `cp -RL <repo>/skills/<name>/. <installed>/` and confirm with `skill_view(<name>)`.

Always diff before re-copying; never bulk-overwrite the installed tree from the repo without checking for local additions first. Report per-skill: in-sync / repo-newer / local-only changes found.