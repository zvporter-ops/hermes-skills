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
7. **If the backend lives on a host the Mac cannot reach, own the tunnel too.** A dashboard on the Mac whose data sources sit on a home-LAN node reads "host unreachable" from anywhere off-LAN while the dashboard itself is perfectly healthy. Do not patch the service config to a LAN IP and hope: put a persistent SSH tunnel in front of each unreachable backend (`ssh -N -L 127.0.0.1:<port>:<lan-ip>:<svc-port> <reachable-host>`), point the service at `127.0.0.1:<port>`, and have the watchdog own the tunnel *and* the process — tunnel first, then service, each reported on its own line. Diagnose the hop's path type before tuning anything (`tailscale status` → `direct` vs `relay`): over a relay the SSH session times out every few minutes and no config change fixes it. Recipe, ssh flags, keepalive tuning, and the ordering/probe details: `references/remote-backend-tunnel.md`.
8. **Verify the behavior, not the files.** Run `scripts/verify_local_service.sh` with the service's env vars set: it lints the plist, asserts every `ProgramArguments` path exists, syntax-checks the watchdog, proves the healthy path is silent, then kills the service and proves the watchdog brings it back and live data resumes.

## Pitfalls

- **Bare interpreter in `ProgramArguments`.** launchd's PATH excludes user-installed toolchains, so the service works interactively and dies at boot with `ExitStatus 127` and only a stderr line to show for it. Pin the absolute path.
- **Relative paths.** Set `WorkingDirectory` and keep every argv path absolute; a server that resolves `./data` from cwd writes into `/` under launchd.
- **`KeepAlive` without `RunAtLoad`** waits for a first exit before starting — the service reads as installed and is not running.
- **An undetached restart dies with the watchdog.** `nohup <bin> <entry> >>log 2>&1 &` then re-probe; a bare background start leaves the watchdog reporting "restarted" against a port that is dead seconds later.
- **HTTP 200 is not health.** Assert the body's own state field (`"ok":true`) or a real metric; dashboards serve 200 while their upstream is unreachable.
- **API green is not UI green.** A per-node metrics endpoint returning `online: true` says nothing about whether the page lists that node. Read the rendered page (preview pane, or headless fetch of the DOM) before telling the user "it shows both" — a node missing from the UI is a config gap (unregistered unit) or a stale page, and the user will spot it in the first second.
- **One "down" line hides which half broke.** When the watchdog supervises a process *and* a tunnel (or any two independent pieces), emit a distinct line per failed piece; a single "service DOWN" forces the next session to re-diagnose which layer died.
- **A watchdog that speaks every tick gets muted.** Healthy path must be `exit 0` with empty stdout — under `no_agent` every byte is delivered. A watchdog that legitimately fires on every tick (a flapping tunnel) belongs on `deliver: local` with its line kept in the log; otherwise a working repair reads to the user as a stream of alerts.
- **"Host unreachable" off-LAN is usually the path, not the config.** When the Mac reaches the backend hop only through a VPN/relay, SSH drops mid-session and the tunnel flaps while every config key is correct. Probe the path (`tailscale status`, `netcheck` for empty PortMapping) before editing service config; harden keepalives so each drop is short and the watchdog restores it, and hand the user the router-side fix (UPnP/NAT-PMP or the tailnet UDP port forwarded) as the durable answer.
- **Kill by resolved pid, prove it died, and quiet the supervisor.** Resolve the listener (`lsof -ti tcp:<port>`) and kill that pid, then `ps -p <pid>` before probing — `pkill -f <entry.js>` is unreliable here because the pattern also appears in the command line of the shell that invoked it (pkill can match the wrapper and leave the target running, or kill the wrapper mid-script), and because a live supervisor (cron watchdog tick, `KeepAlive`) can resurrect the process inside the probe window, which reads exactly like "kill ineffective". Pause the supervising tick for the duration of the down-path test, then restore it.
- **The down-path test kills the user's live service.** Do it anyway, but re-probe health *and* confirm the process is alive in the same run, so the system is left up.
- **A healthy service with a dead entry point is not a service fault.** When the dashboard answers `{"ok":true}` but the Dock icon / installed web app does nothing, the fault is the launcher layer, not launchd: diagnose the app shim (stale process after an in-place app update, or a shim handed to the wrong profile) per the `macos-app-launch-diagnostics` skill. Restarting the browser process fixes it; reinstalling the web app or editing the plist does not.
- **A service started from inside Hermes is a child of the gateway.** `terminal(background=true)` gives you a supervisor-managed process whose parent is the gateway, so it dies on every gateway restart — including the restart that installs its LaunchAgent. Until the plist is bootstrapped from the user's shell, the `no_agent` cron watchdog is the only revival path; quote downtime as up to one tick and name the degraded fallback, never "it survives restarts".
- **Both supervisor installs are refused from inside the gateway.** `launchctl bootstrap/bootout/kickstart` and `hermes gateway restart` are rejected by the lifecycle guard, so the last step of this procedure is always: hand the user the exact commands, list what is verified now versus unproven until they run them, and do not mark the service as persistent on the strength of the plist existing on disk.
- **Don't claim reboot survival you did not observe.** Verified: plist parses, paths exist, watchdog restarts. Unproven by design: autostart-at-login and post-reboot behavior.

## Reporting

Close with two lists — verified here (with the commands' output quoted) and unproven by design (bootstrap, reboot survival). When the repo ships no test target, label the run "ad-hoc green, no suite" rather than implying a suite exists.

## Support Files

- `templates/launchagent.plist` — LaunchAgent skeleton with `__PLACEHOLDER__` fields.
- `templates/watchdog.sh` — silent-when-healthy watchdog that restarts detached and always exits 0.
- `scripts/verify_local_service.sh` — env-parameterized plist + watchdog + down-path verifier.
- `references/remote-backend-tunnel.md` — reaching an off-LAN backend from a local service: tunnel flags, config wiring, watchdog ordering, and what to hand the user when the clean fix needs admin rights.
