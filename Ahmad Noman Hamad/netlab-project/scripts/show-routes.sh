#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# show-routes.sh - routing tables: FRR RIB on routers, kernel table on hosts
# Usage: show-routes.sh [ospf]   ('ospf' shows only OSPF-learned routes)
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need_lab
for r in "${ROUTERS[@]}"; do
  hdr "$r routing table"
  if [[ "${1:-}" == "ospf" ]]; then vty "$r" "show ip route ospf"; else vty "$r" "show ip route"; fi
done
for h in "${HOSTS[@]}"; do
  hdr "$h kernel routing table"
  nx "$h" ip route
done
