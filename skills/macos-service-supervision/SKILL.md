---
name: macos-service-supervision
description: "Use when a local service must run always-on on macOS."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [macos, launchd, launchagent, watchdog, service, monitoring, persistence]
---

# macOS Service Supervision

Standing up a local daemon on this Mac — a dashboard, an API, an inference proxy, a scraper — so it survives logout/reboot, self-heals when it dies, and can be *proven* running instead of left as a background `&` that dies with the shell that started it.

## When to Use

- "monitor X", "keep X running", "start X at login", "run this dashboard on my Mac"
- Installing a third-party repo that ships a server (node / python / go) and the user wants it persistent
- A local service that dies silently and needs a supervisor plus alerting

## Procedure

1. **Prove the service runs by hand first.** Read the real start command out of the repo (`package.json` scripts, README, entry file), start it in the foreground, and curl its health or root endpoint. Never write a plist for a command you have not watched work.
2. **Pin the interpreter by absolute path.** launchd runs with a minimal PATH — no nvm, no pyenv, no shell init. Resolve once with `command -v node` / `command -v python3` and put that absolute path in `ProgramArguments`.
3. **Install the repo at a stable path** (`~/<repo>`), never in a temp dir or an unzipped `~/Downloads` copy the user may move or clean up.
4. **Write the LaunchAgent** to `~/Library/LaunchAgents/<reverse-dns>.plist` with `Label`, `ProgramArguments` (absolute binary + absolute entry script), `WorkingDirectory` (the repo root), `RunAtLoad=true`, `KeepAlive=true`, and `StandardOutPath` / `StandardErrorPath` under a writable log dir. Template: `templates/launchagent.plist`.
5. **Load it from the user's own shell:** `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/<label>.plist`. If the load is refused from the agent's command path, hand the user that exact command and state plainly that boot-time autostart is unproven — never report it as working.
6. **Add a watchdog only for the failure KeepAlive cannot see.** KeepAlive restarts a *dead process*; a watchdog catches the *live but broken* case (wedged port, upstream gone). Write it as a Hermes `no_agent` cron script on a 5–10 min tick (see `reliable-cron-jobs`): silent + `exit 0` when healthy, one line when it restarts something, restart detached. Template: `templates/watchdog.sh`.
7. **Verify the behavior, not the files.** Run `scripts/verify_local_service.sh` with the service's env vars set: it lints the plist, asserts every `ProgramArguments` path exists, syntax-checks the watchdog, proves the healthy path is silent, then kills the service and proves the watchdog brings it back and live data resumes.

## Pitfalls

- **Bare interpreter in `ProgramArguments`.** launchd's PATH excludes user-installed toolchains, so the service works interactively and dies at boot with `ExitStatus 127` and only a stderr line to show for it. Pin the absolute path.
- **Relative paths.** Set `WorkingDirectory` and keep every argv path absolute; a server that resolves `./data` from cwd writes into `/` under launchd.
- **`KeepAlive` without `RunAtLoad`** waits for a first exit before starting — the service reads as installed and is not running.
- **An undetached restart dies with the watchdog.** `nohup <bin> <entry> >>log 2>&1 &` then re-probe; a bare background start leaves the watchdog reporting "restarted" against a port that is dead seconds later.
- **HTTP 200 is not health.** Assert the body's own state field (`"ok":true`) or a real metric; dashboards serve 200 while their upstream is unreachable.
- **A watchdog that speaks every tick gets muted.** Healthy path must be `exit 0` with empty stdout — under `no_agent` every byte is delivered.
- **Kill by entry-file path, not by port.** `pkill -f <entry.js>` simulates the outage; sleep ~2s before probing so you measure the restart, not the dying process.
- **The down-path test kills the user's live service.** Do it anyway, but re-probe health *and* confirm the process is alive in the same run, so the system is left up.
- **Don't claim reboot survival you did not observe.** Verified: plist parses, paths exist, watchdog restarts. Unproven by design: autostart-at-login and post-reboot behavior.

## Reporting

Close with two lists — verified here (with the commands' output quoted) and unproven by design (bootstrap, reboot survival). When the repo ships no test target, label the run "ad-hoc green, no suite" rather than implying a suite exists.

## Support Files

- `templates/launchagent.plist` — LaunchAgent skeleton with `__PLACEHOLDER__` fields.
- `templates/watchdog.sh` — silent-when-healthy watchdog that restarts detached and always exits 0.
- `scripts/verify_local_service.sh` — env-parameterized plist + watchdog + down-path verifier.
