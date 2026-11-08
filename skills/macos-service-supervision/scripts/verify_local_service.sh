#!/bin/bash
# Ad-hoc verifier for a launchd-managed local service + its watchdog.
#
# Usage:
#   SERVICE_PLIST=~/Library/LaunchAgents/com.x.y.plist \
#   SERVICE_WATCHDOG=~/.hermes/scripts/x_watchdog.sh \
#   SERVICE_URL=http://127.0.0.1:5555/api/health \
#   SERVICE_EXPECT='"ok":true' \
#   SERVICE_PATTERN='server/index.js' \
#   bash verify_local_service.sh
#
# NOTE: this KILLS the service to prove the restart path, then leaves it running.
set -u
: "${SERVICE_PLIST:?}" "${SERVICE_WATCHDOG:?}" "${SERVICE_URL:?}" "${SERVICE_EXPECT:?}" "${SERVICE_PATTERN:?}"

f=0; ok(){ echo "PASS: $*"; }; no(){ echo "FAIL: $*"; f=1; }
h(){ curl -s -m 5 "$SERVICE_URL"; }

plutil -lint "$SERVICE_PLIST" >/dev/null 2>&1 && ok "plist parses" || no "plist parses"
for k in Label RunAtLoad KeepAlive WorkingDirectory; do
  v=$(plutil -extract "$k" raw -o - "$SERVICE_PLIST" 2>/dev/null)
  [ -n "$v" ] && ok "$k = $v" || no "$k missing"
done

# Every argv path must exist: a missing absolute bin is the classic launchd 127.
plutil -extract ProgramArguments json -o - "$SERVICE_PLIST" | python3 -c 'import sys, json, os
bad = 0
for p in json.load(sys.stdin):
    if os.path.exists(p): print("PASS: arg " + p)
    else: print("FAIL: arg " + p); bad = 1
raise SystemExit(bad)' || f=1

bash -n "$SERVICE_WATCHDOG" && ok "watchdog syntax" || no "watchdog syntax"
[ -x "$SERVICE_WATCHDOG" ] && ok "watchdog executable" || no "watchdog executable"

# Healthy path: silent, exit 0 (anything on stdout becomes a cron notification).
out=$("$SERVICE_WATCHDOG"); rc=$?
[ $rc -eq 0 ] && [ -z "$out" ] && ok "healthy: exit 0, silent" || no "healthy: rc=$rc out='$out'"

# Down path: kill, expect restart + recovery + live data.
pkill -f "$SERVICE_PATTERN"; sleep 2
h | grep -qF -- "$SERVICE_EXPECT" && no "kill did not stop service" || ok "service stopped"
out=$("$SERVICE_WATCHDOG")
case "$out" in *restarted*) ok "down: $out";; *) no "down: '$out'";; esac
sleep 1
h | grep -qF -- "$SERVICE_EXPECT" && ok "health restored" || no "health restored"
pgrep -f "$SERVICE_PATTERN" >/dev/null && ok "process alive" || no "process alive"

echo ---
[ $f -eq 0 ] && echo "ALL PASSED" || echo "FAILURES PRESENT"
exit $f
