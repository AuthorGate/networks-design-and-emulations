#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  status.sh - live status of the Sh!Va lab
#  Exit: 0 = all 5 nodes running, 1 = not running / degraded, 3 = blocked
# =============================================================================
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
QUIET=0; [[ "${1:-}" == "-q" ]] && QUIET=1

if ! docker_ok; then
  (( QUIET )) && { echo "BLOCKED (no Docker access)"; exit 3; }
  need_docker
fi
n=$(lab_running_count)
if (( QUIET )); then
  if (( n >= ${#NODES[@]} )); then echo "RUNNING ($n/${#NODES[@]})"; exit 0
  elif (( n > 0 )); then echo "DEGRADED ($n/${#NODES[@]})"; exit 1
  # A leftover netlab.lock is intentionally NOT mentioned in this one-line
  # header status: start.sh detects and recovers it automatically and logs the
  # details; the full (non -q) status view below still explains it.
  else echo "STOPPED"; exit 1; fi
fi

banner "Laboratory status"
hdr "Containers (label containerlab=$LAB_NAME)"
printf '%-18s %-28s %s\n' NAME STATUS IMAGE
lab_containers | awk -F'\t' '{printf "%-18s %-28s %s\n",$1,$2,$3}'
if (( n == 0 )); then
  [[ -e "$NETLAB_LOCK" ]] && warn "netlab.lock is left over from a previous run (reboot/crash); scripts/start.sh verifies it is stale, backs it up to $LOCK_BACKUP_DIR and redeploys automatically"
  err "Lab is not running"; exit 1
fi

hdr "OSPF adjacencies"
for r in "${ROUTERS[@]}"; do
  full=$(vty "$r" "show ip ospf neighbor" 2>/dev/null | grep -c 'Full/')
  want=$(labdata ospf-peers "$r" | wc -l)
  if (( full >= want )); then ok "$r: $full/$want neighbours FULL"; else warn "$r: $full/$want neighbours FULL"; fi
done

hdr "Data-plane reachability (PC1 <-> PC2)"
pc2=$(labdata ip pc2); pc1=$(labdata ip pc1)
nx pc1 ping -c2 -W1 "$pc2" >/dev/null 2>&1 && ok "pc1 -> pc2 ($pc2)" || err "pc1 -> pc2 ($pc2)"
nx pc2 ping -c2 -W1 "$pc1" >/dev/null 2>&1 && ok "pc2 -> pc1 ($pc1)" || err "pc2 -> pc1 ($pc1)"

(( n >= ${#NODES[@]} )) && { ok "Lab RUNNING ($n/${#NODES[@]} containers)"; exit 0; }
warn "Lab DEGRADED ($n/${#NODES[@]} containers)"; exit 1
