#!/usr/bin/env bash
# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# status.sh - is the web dashboard running, and is it healthy?
set -uo pipefail
source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/common.sh"
if pid=$(backend_pid); then
  host=$(tr '\0' ' ' < "/proc/$pid/cmdline" | sed -E 's/.*--host ([^ ]+).*/\1/')
  port=$(tr '\0' ' ' < "/proc/$pid/cmdline" | sed -E 's/.*--port ([0-9]+).*/\1/')
  if curl -fsS "http://$host:$port/api/health" >/dev/null 2>&1; then ok "RUNNING (pid $pid) at http://$host:$port"; else warn "process $pid alive but /api/health not answering"; exit 1; fi
  echo "  lab: $("$PROJECT_DIR/scripts/status.sh" -q 2>/dev/null)"
  echo "  token file: $TOKEN_FILE   audit log: $WEB_STATE/audit.log   server log: $SERVER_LOG"
else
  warn "STOPPED (start with ./web-dashboard/start.sh)"; exit 1
fi
