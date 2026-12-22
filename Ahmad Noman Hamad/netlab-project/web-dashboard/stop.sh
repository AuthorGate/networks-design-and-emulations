#!/usr/bin/env bash
# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# stop.sh - stop the web dashboard backend gracefully. On shutdown the backend
# stops its continuous ping, cancels a running experiment (failover.sh restores
# the link in its trap) and restores a manually cut R2-R3 link.
# The containerlab laboratory itself is NOT stopped.
set -euo pipefail
source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/common.sh"
if ! pid=$(backend_pid); then
  ok "dashboard backend is not running"
  [[ -f "$PID_FILE" ]] && rm -f -- "${PID_FILE:?}"
  exit 0
fi
say "stopping backend (pid $pid) - waiting for safe shutdown (link restore, ping stop)"
kill -TERM "$pid"
for _ in $(seq 1 120); do
  [[ -d "/proc/$pid" ]] || break
  sleep 0.5
done
if [[ -d "/proc/$pid" ]]; then warn "backend still running after 60 s - sending SIGKILL"; kill -KILL "$pid" 2>/dev/null || true; fi
rm -f -- "${PID_FILE:?}"
ok "dashboard stopped (the network laboratory keeps running)"
