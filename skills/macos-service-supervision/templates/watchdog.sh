#!/bin/bash
# Watchdog for __NAME__. Contract: silent + exit 0 when healthy; one line when it restarts.
# Runs as a Hermes no_agent cron script -- every byte of stdout is delivered, so say nothing
# on the happy path. Always exits 0: a non-zero exit records a cron failure with no message.
set -u
NAME="__NAME__"
URL="__HEALTH_URL__"
EXPECT="__HEALTH_EXPECT__"
BIN="__ABSOLUTE_BIN__"
ENTRY="__ABSOLUTE_ENTRY__"
WORKDIR="__ABSOLUTE_WORKDIR__"
LOG="__ABSOLUTE_LOGDIR__/__NAME__.log"

healthy() { curl -s -m 5 "$URL" 2>/dev/null | grep -qF -- "$EXPECT"; }

healthy && exit 0

cd "$WORKDIR" 2>/dev/null || { echo "[ERROR] $NAME workdir missing: $WORKDIR"; exit 0; }

# Detached: a bare background start dies with this script.
nohup "$BIN" "$ENTRY" >>"$LOG" 2>&1 &
pid=$!
sleep 3

if healthy; then
  echo "$NAME was down - restarted on $URL (pid $pid)"
else
  echo "[ERROR] $NAME down and restart failed - see $LOG"
fi
exit 0
