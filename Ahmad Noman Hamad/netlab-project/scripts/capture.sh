#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  capture.sh - capture lab-only OSPF + ICMP traffic into Wireshark PCAPs
#
#  tcpdump runs INSIDE the router containers on data-plane interfaces only
#  (never eth0/management, never host NICs), with the filter
#  'ip proto 89 or icmp'. The PCAP stream is written to captures/ on the host.
#  While capturing, PC1 pings PC2 so ICMP Echo Request/Reply are present.
#
#  Usage: capture.sh [-d SECONDS] [node:intf ...]
#    default targets: r2:<r2->pc1 LAN> r2:<r2->r3> r2:<r2->r1>
# =============================================================================
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
DUR=20
[[ "${1:-}" == "-d" ]] && { DUR="$2"; shift 2; }
[[ "${1:-}" =~ ^(-h|--help)$ ]] && { sed -n '2,13p' "$0"; exit 0; }
banner "Packet capture (${DUR}s)"
need_lab; need_cmd tcpdump
refresh_nodes_json

targets=("$@")
if (( ${#targets[@]} == 0 )); then
  read -r a _ _ _ < <(labdata link r2 pc1); targets+=("r2:$a")
  read -r a _ _ _ < <(labdata link r2 r3);  targets+=("r2:$a")
  read -r a _ _ _ < <(labdata link r2 r1);  targets+=("r2:$a")
fi
STAMP=$(date +%Y%m%d-%H%M%S); CAP="$PROJECT_DIR/captures"; mkdir -p "$CAP"
pids=(); files=()
for t in "${targets[@]}"; do
  n="${t%%:*}"; i="${t#*:}"
  [[ "$i" == eth0 ]] && { warn "skipping $t (management interface)"; continue; }
  ensure_pkg "$n" tcpdump tcpdump || { blocked "tcpdump not available in $n"; exit 3; }
  f="$CAP/$STAMP-$n-$i.pcap"; files+=("$f")
  docker exec "$(cname "$n")" timeout "$DUR" tcpdump -i "$i" -U -n -s 0 -w - 'ip proto 89 or icmp' \
    > "$f" 2> "$f.log" & pids+=($!)
  info "capturing on $n $i -> ${f#"$PROJECT_DIR"/}"
done
sleep 2
info "Generating ICMP: pc1 -> pc2 (10 pings) and pc2 -> pc1 (10 pings)"
nx pc1 ping -c 10 -i 0.5 "$(labdata ip pc2)" > "$CAP/$STAMP-ping-pc1-pc2.txt" 2>&1 &
nx pc2 ping -c 10 -i 0.5 "$(labdata ip pc1)" > "$CAP/$STAMP-ping-pc2-pc1.txt" 2>&1 &
wait "${pids[@]}"; wait

hdr "Capture files"
rc=0
for f in "${files[@]}"; do
  pk=$(tcpdump -nr "$f" 2>/dev/null | wc -l)
  if (( pk > 0 )); then ok "$(basename "$f"): $pk packets, $(stat -c %s "$f") bytes"
  else err "$(basename "$f"): EMPTY"; rc=1; fi
done
"$PY" "$PROJECT_DIR/tools/pcap_summary.py" "${files[@]}" > "$CAP/$STAMP-analysis.md" \
  && ok "Analysis: captures/$STAMP-analysis.md" && ln -sfn "$STAMP-analysis.md" "$CAP/latest-analysis.md"
exit $rc
