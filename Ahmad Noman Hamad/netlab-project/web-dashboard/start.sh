#!/usr/bin/env bash
# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  start.sh - start the web dashboard backend (serves the built frontend too)
#
#  Default: binds to 127.0.0.1 only -> reach it from Windows through an SSH
#  tunnel (recommended).  --lan binds to the VM's own address instead and only
#  accepts clients from that /24 (token authentication is always required).
#  Runs as the normal user (docker group, like the existing scripts) - never root.
#
#  Usage: ./web-dashboard/start.sh [--lan] [--port N]
# =============================================================================
set -euo pipefail
source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/common.sh"
LAN=0
while (( $# )); do
  case "$1" in
    --lan) LAN=1; shift;;
    --port) PORT="$2"; shift 2;;
    -h|--help) sed -n '2,13p' "$0"; exit 0;;
    *) fail "unknown option $1";;
  esac
done
[[ "$PORT" =~ ^[0-9]+$ ]] && (( PORT >= 1024 && PORT <= 65535 )) || fail "invalid port $PORT"
(( EUID != 0 )) || fail "do not run the dashboard as root"
[[ -x "$VENV/bin/python" ]] || fail "backend not installed - run ./web-dashboard/install.sh"
[[ -f "$WEB_DIR/frontend/dist/index.html" ]] || fail "frontend not built - run ./web-dashboard/install.sh"
docker info >/dev/null 2>&1 || warn "this user cannot reach Docker - Live Mode will report BLOCKED (Simulation Mode still works)"
mkdir -p "$WEB_STATE"; chmod 700 "$WEB_STATE"

if pid=$(backend_pid); then
  ok "dashboard backend already running (pid $pid)"
else
  HOST=127.0.0.1; IP=$(vm_ip || true)
  if (( LAN )); then
    [[ -n "$IP" ]] || fail "cannot determine the VM address for --lan"
    HOST="$IP"
    export SHIVA_WEB_ALLOWED_NETS="${SHIVA_WEB_ALLOWED_NETS:-${IP%.*}.0/24}"
  fi
  if ss -ltn "sport = :$PORT" 2>/dev/null | grep -q LISTEN; then fail "port $PORT is already in use"; fi
  export SHIVA_WEB_HOST="$HOST" SHIVA_WEB_PORT="$PORT"
  say "starting backend on $HOST:$PORT (log: $SERVER_LOG)"
  cd "$WEB_DIR/backend"
  setsid nohup "$VENV/bin/python" -m uvicorn app.main:app --host "$HOST" --port "$PORT" \
      --no-server-header --timeout-graceful-shutdown 5 >> "$SERVER_LOG" 2>&1 < /dev/null &
  echo $! > "$PID_FILE"
  for _ in $(seq 1 40); do
    curl -fsS "http://$HOST:$PORT/api/health" >/dev/null 2>&1 && break
    sleep 0.5
  done
  curl -fsS "http://$HOST:$PORT/api/health" >/dev/null 2>&1 || { tail -n 20 "$SERVER_LOG" >&2; fail "backend did not become healthy"; }
  ok "backend healthy (pid $(cat "$PID_FILE"))"
fi

IP=$(vm_ip || echo '<VM-IP>')
BOUND=$(tr '\0' ' ' < "/proc/$(backend_pid)/cmdline" | sed -E 's/.*--host ([^ ]+).*/\1/')
TOKEN=$(cat "$TOKEN_FILE" 2>/dev/null || echo '(will be created on first start)')
cat <<MSG

  ${B}Sh!Va Interactive Network Dashboard${Z}
  Developed by ${R}Ahmad Noman Hamad${Z} - Supervisor: ${R}Dr. Jehad Hamamreh${Z}

  Access token (keep it private):   ${B}${TOKEN}${Z}

MSG
if [[ "$BOUND" == 127.0.0.1 ]]; then
cat <<MSG
  ${B}From Windows (PowerShell), recommended - SSH tunnel:${Z}
      ssh -N -L ${PORT}:127.0.0.1:${PORT} ${USER}@${IP}
  then open in the Windows browser:   ${C}http://127.0.0.1:${PORT}${Z}

  On this VM:                          http://127.0.0.1:${PORT}
MSG
else
cat <<MSG
  LAN mode: open ${C}http://${BOUND}:${PORT}${Z} in the Windows browser
  (only clients in ${SHIVA_WEB_ALLOWED_NETS:-the VM subnet} are accepted; the token is still required)
MSG
fi
echo
echo "  Stop with:  ./web-dashboard/stop.sh        Status: ./web-dashboard/status.sh"
