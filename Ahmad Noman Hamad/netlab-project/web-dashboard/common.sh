#!/usr/bin/env bash
# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# Shared settings for start.sh / stop.sh / status.sh / install.sh (sourced, not executed).
# shellcheck disable=SC2034
WEB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$WEB_DIR/.." && pwd)"
STATE_ROOT="${SHIVA_STATE_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}/shiva-netlab}"
WEB_STATE="$STATE_ROOT/web-dashboard"                 # token, audit log, pid, server log (outside the project)
DATA_ROOT="$HOME/.local/share/shiva-web-dashboard"    # Node.js runtime + node_modules (outside the project)
PID_FILE="$WEB_STATE/backend.pid"
SERVER_LOG="$WEB_STATE/server.log"
TOKEN_FILE="$WEB_STATE/access-token"
VENV="$WEB_DIR/backend/.venv"
PORT="${SHIVA_WEB_PORT:-8088}"
NODE_BIN="$DATA_ROOT/node/bin"
if [[ -t 1 && -z "${NO_COLOR:-}" ]]; then R=$'\e[1;91m'; G=$'\e[32m'; Y=$'\e[33m'; C=$'\e[36m'; B=$'\e[1m'; Z=$'\e[0m'; else R=; G=; Y=; C=; B=; Z=; fi
say()  { printf '%s[web]%s %s\n' "$C" "$Z" "$*"; }
ok()   { printf '%s[ OK ]%s %s\n' "$G" "$Z" "$*"; }
warn() { printf '%s[WARN]%s %s\n' "$Y" "$Z" "$*" >&2; }
fail() { printf '%s[FAIL]%s %s\n' "$R" "$Z" "$*" >&2; exit 1; }

# PID of our running backend, verified through /proc (never trust a stale pid file)
backend_pid() {
  [[ -f "$PID_FILE" ]] || return 1
  local pid; pid=$(tr -dc '0-9' < "$PID_FILE")
  [[ -n "$pid" && -r "/proc/$pid/cmdline" ]] || return 1
  tr '\0' ' ' < "/proc/$pid/cmdline" | grep -q 'uvicorn app.main:app' || return 1
  printf '%s' "$pid"
}

vm_ip() { ip -4 -o addr show scope global | awk '$2!~/^(docker|br-|veth|clab)/ {split($4,a,"/"); print a[1]; exit}'; }
