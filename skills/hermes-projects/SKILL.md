---
name: hermes-projects
description: "Create, manage, or delete Hermes Desktop Projects."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [hermes, projects, workspace, desktop]
---

# Hermes Desktop Projects

Manage named workspaces that anchor this chat to a folder and load `.hermes.md`/`AGENTS.md` context.

## The Mental Model

```
Project = Folder + Rules + Persistent Context
```

- **Working directory** becomes the anchored folder
- **Sidebar files** show that project's contents
- **Project context files** (`.hermes.md`, `AGENTS.md`) in the folder load automatically into the system prompt

## Core Workflow

### Step 1 — List existing projects
```python
tool_call(action="list", name="desktop_project")
```
Check `primary_path` for each project. Note which exist on disk and which are broken.

### Step 2 — Verify paths exist before creating
Before creating any project, confirm the target folder exists:
```bash
ls -d /path/to/folder
```
**Hermes does NOT auto-create the folder.** Creating a project pointing to a non-existent path leaves a broken entry.

### Step 3 — Create a project
```python
tool_call(action="create", name="ProjectName", path="/absolute/path/to/folder")
```
This adds an entry to `~/.hermes/projects.db` and it appears in the sidebar.

### Step 4 — Switch to a project (for current session only)
```python
tool_call(action="switch", name="ProjectName")
```
The switch persists only for the current conversation session. New sessions need to re-switch or rely on the project's context file.

### Step 5 — Re-point or remove folder bindings / delete a project
Prefer the `hermes project` CLI over editing `projects.db` by hand — it goes through the same code path the GUI uses:
```bash
hermes project list                       # projects with ids and slugs
hermes project add-folder <slug> <path> --primary   # bind a folder (and make it primary)
hermes project remove-folder <slug> <path>          # unbind a folder
hermes project set-primary <slug> <path>            # path must already be bound
```
Full project deletion still requires SQLite (`DELETE FROM projects WHERE id='p_XXXX'`), and the desktop `tool_call` interface only supports create/switch/list. A `project_folders` row whose `project_id` no longer exists is **inert** — the GUI resolver JOINs `projects`, so orphan binding rows match nothing — but delete them anyway for hygiene.

## How Sessions File Under a Project (audit recipe)

Sessions do **not** live inside project folders. A session row in `state.db` carries only a `cwd` string; the GUI files it under a project when a `project_folders` binding path is a **textual prefix** of that cwd (`project_for_path`: pure string match — no existence check, longest/innermost binding wins, JOIN with `projects` drops orphan bindings). Consequences:
- A session whose cwd is a *deleted* path still files to its old project as long as the binding string still lists that dead path.
- A session with a *canonical* cwd files to **no** project if the project's bindings still point at an old/renamed path — this is why sessions appear "unfiled" after a folder-tree migration.
- Bare home (`/Users/<user>`) and `/` are never-a-workspace dirs — unfiled by design.

**To audit filing**: dump distinct cwds from `state.db` sessions, prefix-match each against live `project_folders` bindings, and report dead-path cwds + canonical-path-with-no-binding separately. After moving a vault tree, **re-point** each project's binding to the canonical path (`add-folder --primary` then `remove-folder` the dead path) — a binding that points only at dead paths silently mis-files every new session started in the real folder, because the new-session workdir resolves to the project's `primary_path`.

**Pitfall (scripting)**: `hermes_cli.projects_db.project_for_path` indexes rows by name (`row["folder"]`) — reuse it from a probe script only with `conn.row_factory = sqlite3.Row`; default tuple rows raise `TypeError: tuple indices...`.

### Step 6 — Add project context (optional but recommended)
Place `.hermes.md` or `AGENTS.md` in the project folder to load custom rules:
```
# My Project

When working in this repo, follow these rules:
- Always read existing files before creating new ones
- Use these specific commands...
```
Discovery order: `.hermes.md` → `AGENTS.md` → `CLAUDE.md` (first match wins).

## Folder Placement Convention

- **Canonical vault root (only one):** `$VAULT_ROOT` (folder case: `AI_Dev`). Verified in projects.db (`vault` project, p_c3a744cb).
- **Active/ongoing projects** → `<canonical-vault>/ProjectName/` (courses, apps, builds, research, writing). E.g. SHBook = `<canonical-vault>/SHBook`.
- **Plans / reference docs** → `Vault_HermeIndex/Plan_Name.md` (the plan file stays there; active work folder goes under the canonical vault).
- **NEVER create, recreate, or write to `~/Vault_01` (home-level).** That stray tree was deleted 2026-09-21 after its SHBook .md strays were merged into the canonical folder. If code or a prompt references a home-level `Vault_01` path, the path is WRONG — use the canonical root. Stray writes there are how the 'wrong vault' bug happened (SHBook outlines were built at the home path, then the project was pointed at the canonical one, leaving split content).
- **Before writing any vault file:** assert the path starts with `$VAULT_ROOT` (or the absolute path of an existing project in projects.db). If it doesn't, stop and fix the path — do not mkdir a new vault tree.
- **Default rule:** if something is actively being built or iterated on, `<canonical-vault>/ProjectName/` is the standard. If unsure, ask the user.

## Renaming a Project Title

When the user changes a project's title/name (not just the folder):
1. Rename the folder: `mv old/ new/`
2. Rename the plan doc if it exists (title is usually in the filename): `mv old.md new.md`
3. Replace ALL in-body references inside the renamed file(s) — use a script, not manual edits:
   ```python
   import re
   with open(path, "r") as f: content = f.read()
   content = content.replace("OldName", "NewName")
   with open(path, "w") as f: f.write(content)
   ```
4. If the plan doc title changed, update the project entry (the `name` in `desktop_project` listing is the human-facing name — suggest renaming to match).

## Sidebar Roots vs. Projects

Hermes Desktop sidebar shows **projects** (explicitly created, stored in `projects.db`) AND **workspace roots** (transient — appear when you navigate into a folder). They look identical in the sidebar but behave differently:
- **Projects** persist across sessions, anchor working directory, load context files
- **Workspace roots** are temporary — created by navigation, not by `desktop_project create`
- The user's Projects tab only shows configured projects. To add a project, use `tool_call(action="create", name="...", path="...")`, not filesystem navigation.
- If a workspace root (Vault tab) appears in the Projects tab but wasn't created as a project, it's likely the `Vault` project already exists. Offer to clean up stale entries.

## Consolidating Split Directories

When a user has duplicate project directories (e.g. `~/Vault_01` and `~/Documents/AI_Dev/Vault_01`) and wants them merged into a canonical location, follow this procedure:

1. **Identify both locations and compare contents**:
   ```bash
   ls -d /path/one /path/two
   diff <(ls /path/one) <(ls /path/two) | head -50
   ```

2. **Pick the canonical location** (usually the one the user references or the deeper hierarchy). Confirm with the user if ambiguous.

3. **List all project paths**:
   ```bash
   sqlite3 ~/.hermes/projects.db "SELECT id, slug, name, primary_path FROM projects;"
   ```
   Note which point to the non-canonical location and which point to the canonical one.

4. **Check for file overlap or orphans** in the non-canonical location:
   ```bash
   find /non-canonical/path -type f
   ```
   For each file found, verify whether it already exists in the canonical location. Move only the missing ones.

5. **Move orphans to canonical**:
   ```bash
   cp /orphan/path/file /canonical/path/file
   ```
   (Copy first; delete only after confirming the copy succeeded.)

6. **Re-point project bindings to the canonical path** — CLI first, no hand-SQL needed:
   ```bash
   hermes project add-folder <slug> "<canonical path>" --primary
   hermes project remove-folder <slug> "<dead home-level path>"
   ```
   Do this for **every** project whose bindings reference the dead location, **including the main Vault project itself** if it points at the wrong root. Leaving a dead-path binding in place is not neutral: session filing is prefix-match on the binding *string*, so new sessions started with the real folder as cwd file to no project.

7. **Verify**: re-query projects.db to confirm all paths resolve correctly.

8. **Remove the empty orphan directory**:
   ```bash
   rmdir /empty/orphan/path
   ```
   If `rmdir` fails, check for leftover contents and recurse: `rm -rf /path` (carefully).

9. **Note case-insensitive filesystem caveat**: on macOS, `Vault_01` and `vault-01` are the same directory. A project pointing to `vault-01` and another to `Vault_01` may both resolve to the same place — just check capitalization consistency, not path differences.

**Pitfall**: If both locations contain different files, copy (not move) the source to the target, then delete only after verification. Losing content to a premature `rm` is a data-loss event.

## Pitfalls

- **Broken paths linger in sidebar** — if you create a project pointing to a folder that doesn't exist, it shows up as a broken entry. Always verify the path exists before creating. Fix by deleting from `projects.db` and recreating with the correct path.
- **Duplicate entries** — creating a project with the same name but different path produces two sidebar entries. Use `projects.db` to clean up the old one.
- **tool_call has no delete action** — `desktop_project` only supports create, switch, list. Folder re-binding goes through the `hermes project` CLI (add-folder/remove-folder/set-primary); only whole-project deletion needs SQLite.
- **Audit "are sessions in the right project?" before blaming sessions** — the mismatch is almost always the *binding*, not the session's cwd. Compare each session cwd against live `project_folders` bindings textually; a stale or dead-path binding mis-files both old and every future session.
- **Projects sidebar cache** — after deleting from `projects.db`, the desktop app may take a moment to refresh the sidebar. If duplicates persist, restart the Hermes Desktop app.
- **Path consistency** — the project's `primary_path` must be the canonical location of that domain of work. If you have `~/Vault_01` and `~/Documents/AI_Dev/Vault_01`, pick one and make the project point there. Duplicate hierarchies create confusion.