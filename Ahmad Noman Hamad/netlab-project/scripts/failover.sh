#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  failover.sh - OSPF fault-tolerance experiment on the R2-R3 link
#
#  Modes:
#    link   (default) 'ip link set <r2-if> down' on R2 -> carrier loss on both
#           veth ends, FRR reacts immediately (interface down event)
#    silent tc netem 100% loss on BOTH ends of R2-R3 -> link stays "up", OSPF
#           must detect the failure with the dead timer (4 s in topology.yml)
#
#  Measures (with real timestamps): packet loss, outage duration, OSPF
#  neighbour loss/recovery, route switch to the R1 path and back.
#  A cleanup trap ALWAYS restores the link, even on error or Ctrl-C.
#  Only lab-internal interfaces are touched - never eth0 / the host's NICs.
#
#  Usage: failover.sh [--mode link|silent] [--down SECONDS] [--capture]
# =============================================================================
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

MODE="link"; HOLD=15; CAPTURE=0
PROBE_INTERVAL=0.02          # 50 probes per second -> 20 ms loss resolution
while (( $# )); do
  case "$1" in
    --mode) MODE="$2"; shift 2;;
    --down) HOLD="$2"; shift 2;;
    --capture) CAPTURE=1; shift;;
    -h|--help) sed -n '2,20p' "$0"; exit 0;;
    *) err "unknown option $1"; exit 2;;
  esac
done
[[ "$MODE" =~ ^(link|silent)$ ]] || { err "mode must be link or silent"; exit 2; }

banner "Failover experiment (mode: $MODE)"
need_lab
refresh_nodes_json

# ---- identify the link and addresses from netlab data -----------------------
read -r R2IF R2IP R3IF R3IP < <(labdata link r2 r3) || die "cannot find R2-R3 link in netlab data"
PC1=$(labdata ip pc1); PC2=$(labdata ip pc2)
PC2LAN=$(labdata lan pc2)
R3RID=$(labdata router-id r3)
[[ "$R2IF" == eth0 || "$R3IF" == eth0 ]] && die "refusing to touch a management interface"
info "Link under test: r2 $R2IF ($R2IP)  <->  r3 $R3IF ($R3IP)"
info "Traffic: pc1 $PC1 -> pc2 $PC2 (destination LAN $PC2LAN)"

wait_ospf_full 60 || die "OSPF is not fully converged - fix the lab before the experiment"
if [[ "$MODE" == silent ]]; then
  for r in r2 r3; do nx "$r" sh -c 'command -v tc' >/dev/null 2>&1 || ensure_pkg "$r" tc iproute2 \
    || { blocked "tc not available in $r - silent mode impossible"; exit 3; }; done
fi

STAMP=$(date +%Y%m%d-%H%M%S)
OUT="$RESULTS/failover/$STAMP-$MODE"; mkdir -p "$OUT"
EV="$OUT/events.csv"; echo "epoch,event" > "$EV"
event() { printf '%s,%s\n' "$(epoch)" "$1" >> "$EV"; info "event: $1"; }
LOG="$OUT/experiment.log"
exec > >(tee -a "$LOG") 2>&1

# ---- cleanup trap: always restore the link ---------------------------------
LINK_TOUCHED=0; BG_PIDS=()
cleanup() {
  local rc=$?
  if (( LINK_TOUCHED )); then
    warn "cleanup: restoring R2-R3 link"
    nx r2 ip link set "$R2IF" up 2>/dev/null
    nx r2 tc qdisc del dev "$R2IF" root 2>/dev/null
    nx r3 tc qdisc del dev "$R3IF" root 2>/dev/null
  fi
  rm -f -- "${OUT:?}/.monitor-run"
  for p in "${BG_PIDS[@]}"; do kill "$p" 2>/dev/null; done
  (( CAPTURE )) && for n in r1 r2; do nx "$n" pkill tcpdump 2>/dev/null; done
  nx r2 pkill -f "ip monitor route" 2>/dev/null
  exit "$rc"
}
trap cleanup EXIT INT TERM

snapshot() {   # snapshot <phase>
  local ph="$1" r
  for r in "${ROUTERS[@]}"; do
    vty "$r" "show ip route" > "$OUT/$ph-routes-$r.txt" 2>&1
    vty "$r" "show ip ospf neighbor" > "$OUT/$ph-ospf-neighbors-$r.txt" 2>&1
  done
  nx pc1 traceroute -n -w 1 -q 1 "$PC2" > "$OUT/$ph-traceroute-pc1-pc2.txt" 2>&1
  nx pc2 traceroute -n -w 1 -q 1 "$PC1" > "$OUT/$ph-traceroute-pc2-pc1.txt" 2>&1
  nx r2 ip route show "$PC2LAN" > "$OUT/$ph-r2-fib-pc2lan.txt" 2>&1
  info "$ph snapshot: r2 -> $PC2LAN $(cat "$OUT/$ph-r2-fib-pc2lan.txt" | grep -o 'via [0-9.]* dev [a-z0-9]*' | head -1)"
  info "$ph traceroute pc1->pc2: $(awk 'NR>1{printf "%s ",$2}' "$OUT/$ph-traceroute-pc1-pc2.txt")"
}

hdr "Phase 1 - normal operation (before failure)"
snapshot before

# ---- background monitors -----------------------------------------------------
TOTAL=$(( HOLD + 35 ))                 # probe duration (s)
touch "$OUT/.monitor-run"
# (a) polled FIB route + FULL neighbour count on r2 (one docker exec per sample)
echo "epoch,nexthops" > "$OUT/route-monitor.csv"
echo "epoch,full_count" > "$OUT/nbr-monitor.csv"
(
  while [[ -f "$OUT/.monitor-run" ]]; do
    out=$(nx r2 sh -c "ip -o route show $PC2LAN; echo NBR \$(vtysh -c 'show ip ospf neighbor' | grep -c Full/)" 2>/dev/null)
    t=$(epoch)
    nh=$(grep -o 'via [0-9.]* dev [a-z0-9]*' <<< "$out" | sort | tr '\n' ' ' | sed 's/ $//')
    printf '%s,%s\n' "$t" "$nh" >> "$OUT/route-monitor.csv"
    printf '%s,%s\n' "$t" "$(awk '/^NBR/ {print $2}' <<< "$out")" >> "$OUT/nbr-monitor.csv"
  done
) & BG_PIDS+=($!)
# (b) event-driven kernel route changes on r2, timestamped on arrival
( nx r2 ip monitor route 2>/dev/null | while IFS= read -r l; do printf '%s,%s\n' "$(epoch)" "$l"; done \
    > "$OUT/r2-ip-monitor-route.log" ) & BG_PIDS+=($!)
# (c) optional packet captures on R1 (alternate path) and R2 eth1
if (( CAPTURE )); then
  specs=("r1 eth1" "r1 eth2" "r2 eth1")
  # silent mode keeps the R2-R3 link up, so the adjacency re-formation (DBD/LSR) can be captured on it
  [[ "$MODE" == silent ]] && specs+=("r2 $R2IF")
  for spec in "${specs[@]}"; do
    set -- $spec
    nx "$1" sh -c "command -v tcpdump" >/dev/null || ensure_pkg "$1" tcpdump tcpdump
    ( docker exec "$(cname "$1")" timeout $((TOTAL + 15)) tcpdump -i "$2" -U -n -w - 'ip proto 89 or icmp' \
        > "$PROJECT_DIR/captures/failover-$STAMP-$MODE-$1-$2.pcap" 2>/dev/null ) & BG_PIDS+=($!)
  done
  info "Capturing OSPF+ICMP on: ${specs[*]}"
fi
sleep 1

# (d) continuous connectivity probe pc1 -> pc2 (runs inside pc1)
event probe_start
( nxi pc1 python3 - "$PC2" "$PROBE_INTERVAL" "$TOTAL" < "$PROJECT_DIR/tools/icmp_probe.py" \
    > "$OUT/probe.csv" 2> "$OUT/probe.err" ) & PROBE_PID=$!
sleep 8

hdr "Phase 2 - failing the R2-R3 link ($MODE)"
LINK_TOUCHED=1
if [[ "$MODE" == link ]]; then
  event link_down; nx r2 ip link set "$R2IF" down || die "could not disable $R2IF"
else
  event link_down
  nx r2 tc qdisc add dev "$R2IF" root netem loss 100% || die "tc on r2 failed"
  nx r3 tc qdisc add dev "$R3IF" root netem loss 100% || die "tc on r3 failed"
fi
for _ in $(seq 1 100); do                    # wait (max ~20 s) for the alternate route
  nh=$(nx r2 ip -o route show "$PC2LAN" | grep -o 'via [0-9.]* dev [a-z0-9]*')
  [[ -n "$nh" && "$nh" != *"$R2IF"* ]] && break; sleep 0.2
done
event route_alternate_seen_by_script
sleep 2
snapshot during
remain=$(( HOLD - 4 )); (( remain > 0 )) && sleep "$remain"

hdr "Phase 3 - restoring the link"
if [[ "$MODE" == link ]]; then
  event link_up; nx r2 ip link set "$R2IF" up
else
  event link_up; nx r2 tc qdisc del dev "$R2IF" root; nx r3 tc qdisc del dev "$R3IF" root
fi
LINK_TOUCHED=0
for _ in $(seq 1 150); do                    # wait (max ~30 s) for adjacency + direct route
  st=$(vty r2 "show ip ospf neighbor" | awk -v id="$R3RID" '$1==id {print $3}')
  nh=$(nx r2 ip -o route show "$PC2LAN" | grep -o "dev $R2IF")
  [[ "$st" == Full* && -n "$nh" ]] && break; sleep 0.2
done
event recovery_seen_by_script
sleep 3
snapshot after

info "Waiting for the probe to finish ..."
wait "$PROBE_PID"
event probe_end
rm -f -- "${OUT:?}/.monitor-run"; sleep 1

hdr "Analysis"
"$PY" "$PROJECT_DIR/tools/analyze_failover.py" "$OUT" "$PROBE_INTERVAL" > "$OUT/analysis-stdout.json" \
  || die "analysis failed"
cat "$OUT/summary.md"
ln -sfn "$(basename "$OUT")" "$RESULTS/failover/latest-$MODE"
ok "Experiment complete - results in ${OUT#"$PROJECT_DIR"/}"
if (( CAPTURE )); then ls -l "$PROJECT_DIR"/captures/failover-"$STAMP"-*.pcap; fi
