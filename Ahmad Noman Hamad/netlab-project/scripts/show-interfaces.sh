#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# show-interfaces.sh - interface status and IPv4 addresses on every lab node
# Usage: show-interfaces.sh [node ...]
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need_lab
targets=("$@"); (( ${#targets[@]} )) || targets=("${NODES[@]}")
for n in "${targets[@]}"; do
  hdr "$n ($(cname "$n"))"
  nx "$n" ip -br -4 addr show | sed 's/^eth0 /eth0 (mgmt) /'
  if [[ " ${ROUTERS[*]} " == *" $n "* ]]; then
    echo; vty "$n" "show interface brief"
  fi
done
