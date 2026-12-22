#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# show-neighbors.sh - OSPF neighbour table of every router (FRR vtysh)
# Usage: show-neighbors.sh [-d]   (-d adds 'show ip ospf interface' details)
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need_lab
for r in "${ROUTERS[@]}"; do
  hdr "$r - router-id $(labdata router-id "$r")"
  vty "$r" "show ip ospf neighbor"
  if [[ "${1:-}" == "-d" ]]; then vty "$r" "show ip ospf interface"; fi
done
