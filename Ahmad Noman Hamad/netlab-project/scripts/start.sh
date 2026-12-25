#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  start.sh - deploy the Sh!Va lab with netlab (no duplicate labs)
#
#  Steps (all driven by the assigned netlab project):
#    1. netlab up --no-config    -> netlab create + containerlab deploy
#    2. netlab initial -l r1,r2,r3 -> netlab pushes FRR config (docker exec)
#    3. Linux hosts: netlab's clab provider runs host scripts with
#       'sudo ip netns exec'. If password-less sudo is unavailable we execute
#       the SAME netlab-generated scripts (node_files/pcX/*) inside the host
#       containers with 'docker exec', so start.sh never waits for a password.
#       Use --native to force 'netlab initial' for every node (asks for sudo).
#    4. install capture/trace tools, wait for OSPF adjacencies
# =============================================================================
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
NATIVE=0
[[ "${1:-}" == "--native" ]] && NATIVE=1
[[ "${1:-}" =~ ^(-h|--help)$ ]] && { echo "usage: $0 [--native]"; exit 0; }

banner "Starting laboratory '$LAB_NAME'"
need_netlab; need_cmd containerlab; need_docker
mkdir -p "$LOGS"
LOG="$LOGS/start-$(date +%Y%m%d-%H%M%S).log"
cd "$PROJECT_DIR" || exit 1

# --- serialise lifecycle operations (start/stop/restart/dashboard) -----------
lifecycle_lock start.sh
migrate_legacy_lock_backups

# --- avoid duplicate labs; recover stopped/partial labs and stale locks -------
hdr "0/4 Pre-flight: lab state and netlab.lock"
lab_probe || { blocked "Docker query failed - not touching the lab or netlab.lock: $LAB_PROBE_ERR"; exit 3; }
info "Docker: $LAB_TOTAL '$LAB_NAME' containers ($LAB_RUNNING running, $LAB_EXITED exited); netlab.lock: $([[ -e "$NETLAB_LOCK" ]] && echo present || echo absent)"
if (( LAB_RUNNING >= ${#NODES[@]} )); then
  ok "Lab '$LAB_NAME' is already running ($LAB_RUNNING containers) - nothing to do"
  exit 0
fi
wait_netlab_idle 180 || die "another netlab/containerlab process is still working on this project"
lab_clean_slate "$LOG"; rc=$?
(( rc == 3 )) && exit 3
(( rc == 0 )) || die "could not prepare a clean slate for deployment - see $LOG"

hdr "1/4 netlab up --no-config"
if ! "$NETLAB" up --no-config </dev/null 2>&1 | tee -a "$LOG"; then
  warn "netlab up failed - cleaning up the partial deployment and retrying once"
  lab_clean_slate "$LOG"; rc=$?
  (( rc == 3 )) && exit 3
  (( rc == 0 )) || die "netlab up failed and the partial deployment could not be cleaned - see $LOG"
  "$NETLAB" up --no-config </dev/null 2>&1 | tee -a "$LOG" || die "netlab up failed twice - see $LOG"
fi
refresh_nodes_json

hdr "2/4 netlab initial (routers: FRR configuration)"
if ! "$NETLAB" initial -l "$(IFS=,; echo "${ROUTERS[*]}")" </dev/null 2>&1 | tee -a "$LOG"; then
  die "netlab initial failed for routers - see $LOG"
fi

hdr "3/4 Host configuration"
if (( NATIVE )) || sudo -n true 2>/dev/null; then
  info "Using native 'netlab initial' for hosts"
  "$NETLAB" initial -l "$(IFS=,; echo "${HOSTS[*]}")" 2>&1 | tee -a "$LOG" || die "host configuration failed"
else
  info "Password-less sudo not available: running netlab-generated host scripts via docker exec"
  for h in "${HOSTS[@]}"; do
    for f in initial routing; do
      src="$PROJECT_DIR/node_files/$h/$f"
      [[ -f "$src" ]] || continue
      if nxi "$h" sh -s < "$src" >> "$LOG" 2>&1; then ok "$h: applied node_files/$h/$f"
      else die "$h: node_files/$h/$f failed - see $LOG"; fi
    done
  done
fi

hdr "4/4 Lab tools + OSPF convergence"
for n in "${NODES[@]}"; do
  missing=()
  # busybox 'ip' lacks '-br'; tests rely on full iproute2
  nx "$n" sh -c 'ip -V 2>&1 | grep -q iproute2' || apk_install "$n" iproute2
  nx "$n" sh -c 'ip -V 2>&1 | grep -q iproute2' || missing+=(iproute2)
  ensure_pkg "$n" tcpdump tcpdump || missing+=(tcpdump)
  ensure_pkg "$n" traceroute traceroute || missing+=(traceroute)
  if (( ${#missing[@]} == 0 )); then ok "$n: iproute2, tcpdump, traceroute ready"
  else warn "$n: could not install: ${missing[*]} (check Internet/DNS from the container)"; fi
done
info "Waiting for all OSPF adjacencies to reach FULL ..."
if wait_ospf_full 90; then ok "All OSPF adjacencies are FULL"
else warn "OSPF not fully converged yet - check scripts/show-neighbors.sh"; fi

echo; ok "Lab '$LAB_NAME' is up. Log: ${LOG#"$PROJECT_DIR"/}"
lab_containers
