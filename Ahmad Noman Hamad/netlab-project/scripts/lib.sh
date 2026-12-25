#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  Sh!Va Network Automation Lab - shared shell library
#  Sourced by every script in scripts/. Provides project paths, colours,
#  logging helpers, dependency checks and project-scoped container helpers.
#
#  Exit code convention used by all scripts:
#    0 = success / PASS      1 = failure / FAIL
#    2 = usage error         3 = BLOCKED (missing permission or dependency)
# =============================================================================

# shellcheck disable=SC2034  # variables are used by the scripts that source this file
# Resolve the project directory from this file's location so scripts work
# from any current working directory.
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PROJECT_DIR
VENV="$PROJECT_DIR/.venv"
NETLAB="$VENV/bin/netlab"
PY="$VENV/bin/python"
DOT="$PROJECT_DIR/tools/dot"
LAB_NAME="shiva"                    # 'name' in topology.yml
CLAB_PREFIX="clab-$LAB_NAME"        # containerlab container name prefix
ROUTERS=(r1 r2 r3)
HOSTS=(pc1 pc2)
NODES=("${ROUTERS[@]}" "${HOSTS[@]}")
RESULTS="$PROJECT_DIR/results"
LOGS="$PROJECT_DIR/logs"
NODES_JSON="$RESULTS/netlab-nodes.json"   # cached `netlab inspect` data model

# ---------- official academic information (project-info.conf) ----------------
# shellcheck source=../project-info.conf
[[ -f "$PROJECT_DIR/project-info.conf" ]] && source "$PROJECT_DIR/project-info.conf"
: "${STUDENT_NAME:=Ahmad Noman Hamad}" "${MAJOR:=Network and Information Security}"
: "${UNIVERSITY:=An-Najah National University}" "${SUPERVISOR:=Dr. Jehad Hamamreh}"
: "${PROJECT_TITLE:=Sh!Va Network Automation Lab}" "${PROJECT_SUBTITLE:=}" "${PROJECT_BRANDING:=Sh!Va}"

# ---------- colours (disabled when not writing to a terminal) ----------------
# Colour only on a real terminal; honours NO_COLOR (https://no-color.org) and
# TERM=dumb, so redirected output (logs, docs, captures) never contains ANSI.
if [[ -t 1 && -z "${NO_COLOR:-}" && "${TERM:-dumb}" != dumb ]]; then
  C_RED=$'\e[31m'; C_GRN=$'\e[32m'; C_YLW=$'\e[33m'; C_BLU=$'\e[34m'
  C_MAG=$'\e[35m'; C_CYN=$'\e[36m'; C_BLD=$'\e[1m'; C_DIM=$'\e[2m'; C_RST=$'\e[0m'
  C_NAME=$'\e[1;91m'                 # bold bright red: student + supervisor names
  C_ID=$'\e[1;36m'                   # bold cyan: student ID
else
  C_RED=; C_GRN=; C_YLW=; C_BLU=; C_MAG=; C_CYN=; C_BLD=; C_DIM=; C_RST=
  C_NAME=; C_ID=
fi
# Highlight helpers: each field is reset immediately so colour never leaks.
hl_name() { printf '%s%s%s' "$C_NAME" "$1" "$C_RST"; }
hl_id()   { printf '%s%s%s' "$C_ID" "$1" "$C_RST"; }

ts()     { date '+%Y-%m-%d %H:%M:%S'; }
epoch()  { date '+%s.%N'; }
info()   { printf '%s[ INFO ]%s %s\n' "$C_BLU" "$C_RST" "$*"; }
ok()     { printf '%s[  OK  ]%s %s\n' "$C_GRN" "$C_RST" "$*"; }
warn()   { printf '%s[ WARN ]%s %s\n' "$C_YLW" "$C_RST" "$*" >&2; }
err()    { printf '%s[ FAIL ]%s %s\n' "$C_RED" "$C_RST" "$*" >&2; }
blocked(){ printf '%s[BLOCKED]%s %s\n' "$C_MAG" "$C_RST" "$*" >&2; }
hdr()    { printf '\n%s%s== %s ==%s\n' "$C_BLD" "$C_CYN" "$*" "$C_RST"; }
die()    { err "$*"; exit 1; }

banner() {
  printf '%s' "$C_CYN"
  cat <<'EOF'
   ____  _     _ __     __
  / ___|| |__ | |\ \   / /_ _
  \___ \| '_ \| | \ \ / / _` |
   ___) | | | |_|  \ V / (_| |
  |____/|_| |_(_)   \_/ \__,_|   Network Automation Lab
EOF
  printf '%s' "$C_RST"
  printf '  %s%s%s\n' "$C_DIM" "${1:-netlab + containerlab + FRRouting + OSPF}" "$C_RST"
}

# ---------- dependency checks -------------------------------------------------
need_cmd() {
  command -v "$1" >/dev/null 2>&1 || { blocked "Required command '$1' not found"; exit 3; }
}

need_netlab() {
  [[ -x "$NETLAB" ]] || { blocked "netlab not installed in $VENV - run scripts/setup.sh"; exit 3; }
}

docker_ok() { docker info >/dev/null 2>&1; }

need_docker() {
  need_cmd docker
  if ! docker_ok; then
    blocked "User '$USER' cannot access the Docker socket (/var/run/docker.sock)."
    blocked "containerlab drops root privileges before calling Docker, so this is required."
    blocked "One-time fix (needs sudo password):  sudo usermod -aG docker $USER  && newgrp docker"
    exit 3
  fi
}

# ---------- project-scoped container helpers ---------------------------------
cname() { printf '%s-%s' "$CLAB_PREFIX" "$1"; }

# Containers that belong to THIS lab only (containerlab sets label containerlab=<lab name>)
lab_containers() {
  docker ps -a --filter "label=containerlab=$LAB_NAME" --format '{{.Names}}\t{{.Status}}\t{{.Image}}'
}

lab_running_count() {
  docker ps --filter "label=containerlab=$LAB_NAME" --filter status=running -q | wc -l
}

lab_running() { [[ "$(lab_running_count)" -ge "${#NODES[@]}" ]]; }

need_lab() {
  need_docker
  lab_running || { err "Lab '$LAB_NAME' is not running (start it with scripts/start.sh)"; exit 1; }
}

# ---------- lifecycle safety: shared concurrency lock + stale netlab.lock -----
# netlab writes netlab.lock in the project directory at 'netlab up' and only
# removes it in a successful 'netlab down'. A host reboot/crash, or a teardown
# done with 'containerlab destroy', leaves the lock behind and every later
# 'netlab up' aborts with "Cannot start another lab in the same directory".
#
# Policy implemented below (used by start.sh / stop.sh / restart.sh):
#   * all lifecycle operations are serialised with flock(1) on a lock file kept
#     OUTSIDE the submission directory ($STATE_DIR);
#   * netlab.lock is only removed when it is PROVEN stale: the Docker query
#     succeeded, zero containers of this lab exist (running, paused, created,
#     restarting or exited) and no netlab/containerlab process is working in
#     the project directory. Otherwise it is left untouched;
#   * a stale lock is never deleted - it is moved (with a .info sidecar) to
#     $LOCK_BACKUP_DIR, outside the submission directory.
STATE_DIR="${SHIVA_STATE_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}/shiva-netlab}"
LOCK_BACKUP_DIR="$STATE_DIR/lock-backups"
LIFECYCLE_LOCK="$STATE_DIR/lifecycle.lock"
LIFECYCLE_OWNER="$STATE_DIR/lifecycle.owner"
NETLAB_LOCK="$PROJECT_DIR/netlab.lock"

# Acquire the shared lifecycle lock (fd 9) for the rest of the calling script.
# Re-entrant for child scripts (restart.sh -> stop.sh/start.sh): a child that
# inherited the locked fd 9 from its parent continues without re-locking.
# Usage: lifecycle_lock <name>   (wait time: $SHIVA_LIFECYCLE_WAIT, default 900 s)
lifecycle_lock() {
  local who="${1:-lifecycle}" wait="${SHIVA_LIFECYCLE_WAIT:-900}"
  if [[ "${SHIVA_LIFECYCLE_HELD:-}" == 1 && "$(readlink "/proc/$$/fd/9" 2>/dev/null)" == "$LIFECYCLE_LOCK" ]]; then
    info "Lifecycle lock inherited from parent operation - continuing"
    return 0
  fi
  need_cmd flock
  mkdir -p "$STATE_DIR" || { blocked "Cannot create state directory $STATE_DIR"; exit 3; }
  exec 9>>"$LIFECYCLE_LOCK" || { blocked "Cannot open $LIFECYCLE_LOCK"; exit 3; }
  if ! flock -n 9; then
    info "Another lifecycle operation is running ($(cat "$LIFECYCLE_OWNER" 2>/dev/null || echo unknown)) - waiting up to ${wait}s"
    if ! flock -w "$wait" 9; then
      err "Timed out after ${wait}s waiting for the lifecycle lock ($LIFECYCLE_LOCK)"
      exit 1
    fi
  fi
  printf '%s pid=%s since %s\n' "$who" "$$" "$(ts)" > "$LIFECYCLE_OWNER"
  export SHIVA_LIFECYCLE_HELD=1
  info "Lifecycle lock acquired ($who)"
}

# Query Docker for every container of this lab (by containerlab label AND by
# name prefix). Sets LAB_TOTAL, LAB_RUNNING, LAB_ACTIVE (anything not exited/
# dead), LAB_EXITED and LAB_STATES. Returns 1 - with LAB_PROBE_ERR set - if any
# Docker query failed, in which case the counters must NOT be trusted.
lab_probe() {
  local a b rc
  LAB_TOTAL=; LAB_RUNNING=; LAB_ACTIVE=; LAB_EXITED=; LAB_STATES=; LAB_PROBE_ERR=
  a=$(docker ps -a --filter "label=containerlab=$LAB_NAME" --format '{{.Names}} {{.State}}' 2>&1); rc=$?
  (( rc == 0 )) || { LAB_PROBE_ERR="docker ps (label) exit $rc: $a"; return 1; }
  b=$(docker ps -a --filter "name=^${CLAB_PREFIX}-" --format '{{.Names}} {{.State}}' 2>&1); rc=$?
  (( rc == 0 )) || { LAB_PROBE_ERR="docker ps (name) exit $rc: $b"; return 1; }
  LAB_STATES=$(printf '%s\n%s\n' "$a" "$b" | awk 'NF == 2' | sort -u)
  LAB_TOTAL=$(printf '%s\n' "$LAB_STATES" | awk 'NF == 2' | wc -l)
  LAB_RUNNING=$(printf '%s\n' "$LAB_STATES" | awk '$2 == "running"' | wc -l)
  LAB_EXITED=$(printf '%s\n' "$LAB_STATES" | awk '$2 == "exited" || $2 == "dead"' | wc -l)
  LAB_ACTIVE=$(( LAB_TOTAL - LAB_EXITED ))
  return 0
}

# List netlab/containerlab processes that may be working on this project:
# cwd == project directory, or cwd unreadable (setuid containerlab) which is
# conservatively treated as "may be ours". Exit 0 = such processes exist.
netlab_busy() {
  "$PY" -I - "$PROJECT_DIR" "$$" <<'PYEOF'
import os, sys
proj, me = os.path.realpath(sys.argv[1]), {os.getpid(), os.getppid(), int(sys.argv[2])}
hits = []
for p in os.listdir('/proc'):
    if not p.isdigit() or int(p) in me:
        continue
    try:
        argv = [a.decode(errors='replace') for a in open(f'/proc/{p}/cmdline', 'rb').read().split(b'\0') if a]
    except OSError:
        continue
    if not {os.path.basename(a) for a in argv[:2]} & {'netlab', 'containerlab', 'clab'}:
        continue
    try:
        cwd = os.path.realpath(os.readlink(f'/proc/{p}/cwd'))
    except OSError:
        cwd = None
    if cwd is None or cwd == proj:
        hits.append(f"pid {p}: {' '.join(argv)[:140]}")
print('\n'.join(hits))
sys.exit(0 if hits else 1)
PYEOF
}

# Pure decision function (unit-tested by qa-check.sh). Arguments:
#   <lock present 0|1> <docker query ok 0|1> <total containers> <active containers> <netlab busy 0|1>
# Prints one of:
#   none           no netlab.lock
#   blocked-docker Docker state unknown          -> never touch the lock
#   busy           netlab/containerlab running   -> never touch the lock
#   active         lab containers running/paused -> lock is ACTIVE, never touch
#   leftover       only exited containers remain -> tear down via netlab first
#   stale          zero containers, nothing running -> safe to back up + remove
stale_lock_decision() {
  local lock="$1" dok="$2" total="$3" active="$4" busy="$5"
  (( lock ))       || { echo none; return; }
  (( dok ))        || { echo blocked-docker; return; }
  (( busy ))       && { echo busy; return; }
  (( active > 0 )) && { echo active; return; }
  (( total > 0 ))  && { echo leftover; return; }
  echo stale
}

# Move a proven-stale netlab.lock to $LOCK_BACKUP_DIR (never deleted).
_backup_stale_lock() {
  local reason="$1" stamp dest mtime boot
  mkdir -p "$LOCK_BACKUP_DIR" || { blocked "Cannot create $LOCK_BACKUP_DIR"; return 3; }
  stamp="$(date +%Y%m%d-%H%M%S)-$$"
  dest="$LOCK_BACKUP_DIR/netlab.lock.$stamp"
  mtime=$(stat -c %Y -- "$NETLAB_LOCK" 2>/dev/null || echo 0)
  boot=$(date -d "$(uptime -s)" +%s 2>/dev/null || echo 0)
  if ! mv -n -- "$NETLAB_LOCK" "$dest" || [[ -e "$NETLAB_LOCK" ]]; then
    err "Could not move $NETLAB_LOCK to $dest"; return 1
  fi
  {
    echo "project_dir=$PROJECT_DIR"
    echo "moved_at=$(date -Is)"
    echo "lock_mtime=$(date -d "@$mtime" -Is 2>/dev/null)"
    echo "host_boot=$(date -d "@$boot" -Is 2>/dev/null)"
    echo "lock_older_than_boot=$([[ "$mtime" -lt "$boot" ]] && echo yes || echo no)"
    echo "reason=$reason"
    echo "docker_lab_containers=0"
  } > "$dest.info"
  ok "Stale netlab.lock backed up to $dest (${reason})"
}

# Recover a stale netlab.lock. Return: 0 = no lock left (none or stale lock
# backed up), 1 = lock is ACTIVE/in use and was left untouched (LOCK_DECISION
# says why), 3 = Docker state could not be verified (lock untouched).
recover_stale_lock() {
  LOCK_DECISION=none
  [[ -e "$NETLAB_LOCK" || -L "$NETLAB_LOCK" ]] || return 0
  if [[ -L "$NETLAB_LOCK" || ! -f "$NETLAB_LOCK" ]]; then
    err "$NETLAB_LOCK is not a regular file - refusing to touch it"; LOCK_DECISION=invalid; return 1
  fi
  local busy=0 procs
  if ! lab_probe; then
    LOCK_DECISION=blocked-docker
    blocked "Docker query failed - netlab.lock left untouched: $LAB_PROBE_ERR"
    return 3
  fi
  procs=$(netlab_busy) && busy=1
  LOCK_DECISION=$(stale_lock_decision 1 1 "$LAB_TOTAL" "$LAB_ACTIVE" "$busy")
  case "$LOCK_DECISION" in
    stale)
      # Re-verify immediately before moving the lock (narrow the race window).
      lab_probe || { LOCK_DECISION=blocked-docker; blocked "Docker query failed on re-check: $LAB_PROBE_ERR"; return 3; }
      netlab_busy >/dev/null && { LOCK_DECISION=busy; warn "netlab became busy - lock kept"; return 1; }
      (( LAB_TOTAL == 0 )) || { LOCK_DECISION=leftover; return 1; }
      warn "netlab.lock is STALE: Docker reports 0 '$LAB_NAME' containers and no netlab/containerlab process is active"
      _backup_stale_lock "zero lab containers and no active netlab process" || return 1
      return 0;;
    busy)   info "netlab.lock is in use by an active process:"; printf '        %s\n' "$procs"; return 1;;
    active) info "netlab.lock is ACTIVE ($LAB_ACTIVE active / $LAB_TOTAL lab containers) - left untouched"; return 1;;
    *)      info "netlab.lock kept ($LOCK_DECISION: $LAB_TOTAL lab containers)"; return 1;;
  esac
}

# Wait until no netlab/containerlab process works on this project.
wait_netlab_idle() {
  local timeout="${1:-120}" start procs; start=$(date +%s)
  while procs=$(netlab_busy); do
    (( $(date +%s) - start >= timeout )) && { err "netlab/containerlab still active after ${timeout}s:"; printf '        %s\n' "$procs" >&2; return 1; }
    info "Waiting for active netlab/containerlab process to finish ..."; sleep 3
  done
  return 0
}

# Move old netlab.lock.backup-* files out of the submission directory.
migrate_legacy_lock_backups() {
  local f
  for f in "$PROJECT_DIR"/netlab.lock.backup-*; do
    [[ -f "$f" && ! -L "$f" ]] || continue
    mkdir -p "$LOCK_BACKUP_DIR" || return 0
    mv -n -- "$f" "$LOCK_BACKUP_DIR/" && info "Moved legacy ${f##*/} to $LOCK_BACKUP_DIR/"
  done
}

# Tear down whatever is left of this lab (stopped / partial deployment) and
# recover a stale lock, so that 'netlab up' can start from a clean slate.
# Uses 'netlab down' first (which removes netlab.lock itself), then
# 'containerlab destroy' as a fallback. Return: 0 ready, 1 failed, 3 blocked.
# Usage: lab_clean_slate <logfile>
lab_clean_slate() {
  local log="${1:-/dev/null}" rc
  lab_probe || { blocked "Docker query failed: $LAB_PROBE_ERR"; return 3; }
  if (( LAB_TOTAL > 0 )); then
    warn "Found $LAB_TOTAL leftover '$LAB_NAME' containers ($LAB_RUNNING running) - tearing them down"
    printf '%s\n' "$LAB_STATES" | sed 's/^/        /'
    if [[ -f "$PROJECT_DIR/netlab.snapshot.pickle" ]]; then
      (cd "$PROJECT_DIR" && "$NETLAB" down </dev/null 2>&1) | tee -a "$log" | tail -n 3
    fi
    lab_probe || { blocked "Docker query failed: $LAB_PROBE_ERR"; return 3; }
    if (( LAB_TOTAL > 0 )); then
      warn "netlab down left $LAB_TOTAL containers - falling back to containerlab destroy"
      if [[ -f "$PROJECT_DIR/clab.yml" ]]; then
        (cd "$PROJECT_DIR" && containerlab destroy -t clab.yml --cleanup </dev/null 2>&1) | tee -a "$log" >/dev/null
      else
        containerlab destroy --name "$LAB_NAME" --cleanup </dev/null 2>&1 | tee -a "$log" >/dev/null
      fi
      lab_probe || { blocked "Docker query failed: $LAB_PROBE_ERR"; return 3; }
      (( LAB_TOTAL == 0 )) || { err "$LAB_TOTAL '$LAB_NAME' containers could not be removed"; return 1; }
    fi
    ok "Leftover containers removed"
  fi
  recover_stale_lock; rc=$?
  case $rc in
    0) return 0;;
    3) return 3;;
    *) err "netlab.lock cannot be safely removed (decision: $LOCK_DECISION)"; return 1;;
  esac
}

# Run a command with a hard time limit in its own session (no controlling TTY,
# stdin=/dev/null). Immune to SIGTTOU/SIGTTIN job-control stops; on timeout the
# WHOLE process group is terminated (TERM+CONT, grace, KILL). Returns 124 on
# timeout. Usage: run_bounded <seconds> <command> [args...]
run_bounded() {
  local limit="${1:?run_bounded: missing timeout}"; shift
  "$PY" -I "$PROJECT_DIR/tools/run_bounded.py" "$limit" --grace 5 -- "$@"
}

# Execute a command inside a lab node
nx()  { local n="$1"; shift; docker exec "$(cname "$n")" "$@"; }
# Execute a command inside a lab node, feeding stdin
nxi() { local n="$1"; shift; docker exec -i "$(cname "$n")" "$@"; }
# Run an FRR vtysh command on a router
vty() { local n="$1"; shift; docker exec "$(cname "$n")" vtysh -c "$*"; }

# Refresh the cached netlab data model (addresses, interface names, neighbours)
refresh_nodes_json() {
  mkdir -p "$RESULTS"
  (cd "$PROJECT_DIR" && "$NETLAB" inspect --format json nodes > "$NODES_JSON.tmp") \
    && mv "$NODES_JSON.tmp" "$NODES_JSON"
}

# Query netlab data via tools/labdata.py (see that file for sub-commands)
labdata() {
  [[ -s "$NODES_JSON" ]] || refresh_nodes_json
  "$PY" "$PROJECT_DIR/tools/labdata.py" "$NODES_JSON" "$@"
}

# First upstream DNS server of the Ubuntu host (systemd-resolved), IPv4 only
host_dns() {
  local d
  d=$(awk '/^nameserver/ {print $2; exit}' /run/systemd/resolve/resolv.conf 2>/dev/null)
  [[ "$d" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] && printf '%s' "$d"
}

# Install an Alpine package in a lab container (FRR and python:alpine images).
# netlab puts eth0 of FRR routers into a 'mgmt' VRF when the host has the vrf
# kernel module loaded; the default table then has no default route and Docker's
# DNS (127.0.0.11) is unreachable. In that case apk runs inside the VRF
# ('ip vrf exec mgmt') with the host's upstream DNS, and resolv.conf is restored
# by a trap afterwards. Usage: apk_install <node> <package...>
apk_install() {
  local n="$1"; shift
  local pkgs="$*" dns
  [[ "$pkgs" =~ ^[a-z0-9._+\ -]+$ ]] || { warn "apk_install: invalid package list"; return 1; }
  if nx "$n" ip link show mgmt type vrf >/dev/null 2>&1; then
    dns=$(host_dns) || { warn "$n: mgmt VRF present but host DNS unknown"; return 1; }
    nx "$n" sh -c "cp /etc/resolv.conf /etc/resolv.conf.shiva-bak || exit 1
      trap 'cat /etc/resolv.conf.shiva-bak > /etc/resolv.conf; rm -f /etc/resolv.conf.shiva-bak' EXIT
      echo 'nameserver $dns' > /etc/resolv.conf
      ip vrf exec mgmt apk add --no-cache $pkgs" >/dev/null 2>&1
  else
    nx "$n" sh -c "apk add --no-cache $pkgs" >/dev/null 2>&1
  fi
}

# Make sure a tool exists inside a container, installing it if needed.
# Usage: ensure_pkg node cmd pkg
ensure_pkg() {
  local n="$1" cmd="$2" pkg="$3"
  nx "$n" sh -c "command -v $cmd" >/dev/null 2>&1 && return 0
  apk_install "$n" "$pkg"
  nx "$n" sh -c "command -v $cmd" >/dev/null 2>&1
}

# Wait until every router reports the expected number of FULL OSPF neighbours
wait_ospf_full() {
  local timeout="${1:-90}" start; start=$(date +%s)
  while (( $(date +%s) - start < timeout )); do
    local all=1 r
    for r in "${ROUTERS[@]}"; do
      local want have
      want=$(labdata ospf-peers "$r" | wc -l)
      have=$(vty "$r" "show ip ospf neighbor" 2>/dev/null | grep -c 'Full/')
      (( have >= want )) || all=0
    done
    (( all )) && return 0
    sleep 2
  done
  return 1
}
