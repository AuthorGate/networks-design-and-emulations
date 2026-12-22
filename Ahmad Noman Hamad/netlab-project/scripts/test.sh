#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  test.sh - automated network validation with PASS / FAIL / BLOCKED results
#
#  Every expected value (interface names, addresses, neighbours) is read from
#  netlab's data model, never hard-coded. Raw command outputs are stored in
#  results/tests/<timestamp>/ and summarised in results/test-summary.{md,json}.
#  Exit: 0 = all PASS, 1 = at least one FAIL, 3 = BLOCKED (lab not reachable)
# =============================================================================
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
banner "Network validation"
need_netlab

STAMP=$(date +%Y%m%d-%H%M%S)
OUT="$RESULTS/tests/$STAMP"; mkdir -p "$OUT"
TSV="$OUT/results.tsv"; : > "$TSV"
PASS=0; FAIL=0; BLK=0

record() {   # record <id> <description> <PASS|FAIL|BLOCKED> <detail> [evidence-file]
  local id="$1" name="$2" st="$3" det="$4" ev="${5:-}"
  printf '%s\t%s\t%s\t%s\t%s\n' "$id" "$name" "$st" "$det" "${ev#"$PROJECT_DIR"/}" >> "$TSV"
  case $st in
    PASS) ((PASS++)); ok  "$id $name - $det";;
    FAIL) ((FAIL++)); err "$id $name - $det";;
    *)    ((BLK++));  blocked "$id $name - $det";;
  esac
}

finish() {
  "$PY" - "$TSV" "$RESULTS" "$STAMP" <<'PYEOF'
import csv, json, sys
tsv, res, stamp = sys.argv[1:]
rows = [dict(zip(["id","test","status","detail","evidence"], r))
        for r in csv.reader(open(tsv), delimiter="\t")]
summary = {"run": stamp, "total": len(rows),
           "pass": sum(r["status"] == "PASS" for r in rows),
           "fail": sum(r["status"] == "FAIL" for r in rows),
           "blocked": sum(r["status"] == "BLOCKED" for r in rows), "tests": rows}
json.dump(summary, open(f"{res}/test-summary.json", "w"), indent=2)
with open(f"{res}/test-summary.md", "w") as f:
    f.write(f"# Network Validation Results\n\nRun: `{stamp}` (raw outputs: `results/tests/{stamp}/`)\n\n")
    f.write(f"**Total {summary['total']} | PASS {summary['pass']} | FAIL {summary['fail']} | BLOCKED {summary['blocked']}**\n\n")
    f.write("| ID | Test | Status | Detail | Evidence |\n|---|---|---|---|---|\n")
    for r in rows:
        f.write(f"| {r['id']} | {r['test']} | **{r['status']}** | {r['detail']} | `{r['evidence']}` |\n")
PYEOF
  cp "$TSV" "$RESULTS/test-summary.tsv"
  hdr "Summary"
  printf 'PASS %s%d%s   FAIL %s%d%s   BLOCKED %s%d%s   (results/test-summary.md)\n' \
    "$C_GRN" "$PASS" "$C_RST" "$C_RED" "$FAIL" "$C_RST" "$C_MAG" "$BLK" "$C_RST"
  (( FAIL )) && exit 1; (( BLK )) && exit 3; exit 0
}

# ---- T01 Docker / lab reachability -----------------------------------------
hdr "Lab state"
if ! docker_ok; then
  record T01 "Docker access" BLOCKED "user cannot access /var/run/docker.sock"
  finish
fi
docker ps -a --filter "label=containerlab=$LAB_NAME" --format '{{.Names}} {{.Status}} {{.Image}}' > "$OUT/containers.txt"
n=$(lab_running_count)
if (( n == ${#NODES[@]} )); then record T01 "All 5 lab containers running" PASS "$n/${#NODES[@]} running" "$OUT/containers.txt"
else record T01 "All 5 lab containers running" FAIL "$n/${#NODES[@]} running" "$OUT/containers.txt"; finish; fi
refresh_nodes_json

# ---- T02/T03 interfaces ------------------------------------------------------
hdr "Interfaces and addressing"
bad_ip=""; bad_up=""
for n in "${NODES[@]}"; do nx "$n" ip -br -4 addr show > "$OUT/ip-addr-$n.txt" 2>&1; done
while read -r node ifn addr; do
  grep -qE "^$ifn(@\S+)?\s.*\b${addr//./\\.}\b" "$OUT/ip-addr-$node.txt" || bad_ip+="$node/$ifn "
  grep -qE "^$ifn(@\S+)?\s+UP\b" "$OUT/ip-addr-$node.txt" || bad_up+="$node/$ifn "
done < <(labdata ifaces)
cnt=$(labdata ifaces | wc -l)
[[ -z "$bad_ip" ]] && record T02 "IPv4 addresses match netlab plan" PASS "$cnt/$cnt interfaces" "$OUT/ip-addr-r1.txt" \
                   || record T02 "IPv4 addresses match netlab plan" FAIL "mismatch: $bad_ip"
[[ -z "$bad_up" ]] && record T03 "Data-plane interfaces operationally UP" PASS "$cnt/$cnt UP" \
                   || record T03 "Data-plane interfaces operationally UP" FAIL "down: $bad_up"

# ---- T04 FRR / OSPF process -------------------------------------------------
hdr "OSPF control plane"
for r in "${ROUTERS[@]}"; do
  vty "$r" "show ip ospf" > "$OUT/ospf-$r.txt" 2>&1
  vty "$r" "show ip ospf neighbor" > "$OUT/ospf-neighbors-$r.txt" 2>&1
  vty "$r" "show ip ospf neighbor json" > "$OUT/ospf-neighbors-$r.json" 2>&1
  vty "$r" "show ip route" > "$OUT/routes-$r.txt" 2>&1
  vty "$r" "show ip route ospf json" > "$OUT/routes-ospf-$r.json" 2>&1
  vty "$r" "show running-config" > "$OUT/running-config-$r.txt" 2>&1
done
proc_bad=""
for r in "${ROUTERS[@]}"; do
  rid=$(labdata router-id "$r")
  grep -q "OSPF Routing Process, Router ID: $rid" "$OUT/ospf-$r.txt" || proc_bad+="$r "
done
[[ -z "$proc_bad" ]] && record T04 "OSPF process running with netlab router-ids" PASS "r1/r2/r3 router-id = loopback" "$OUT/ospf-r1.txt" \
                     || record T04 "OSPF process running with netlab router-ids" FAIL "bad: $proc_bad"

# ---- T05 OSPF adjacencies FULL ----------------------------------------------
adj_bad=""; adj_txt=""
for r in "${ROUTERS[@]}"; do
  while read -r peer rid ifn; do
    st=$("$PY" -c "
import json,sys
d=json.load(open('$OUT/ospf-neighbors-$r.json'))
n=d.get('neighbors',{}).get('$rid',[])
n=n if isinstance(n,list) else [n]
print(next((x.get('nbrState',x.get('state','?')) for x in n),'absent'))" 2>/dev/null)
    adj_txt+="$r-$peer:$st "
    [[ "$st" == Full* ]] || adj_bad+="$r-$peer($st) "
  done < <(labdata ospf-peers "$r")
done
[[ -z "$adj_bad" ]] && record T05 "All OSPF adjacencies FULL" PASS "$adj_txt" "$OUT/ospf-neighbors-r1.txt" \
                    || record T05 "All OSPF adjacencies FULL" FAIL "$adj_bad"

# ---- T06 remote prefixes learned via OSPF -----------------------------------
miss=""
for r in "${ROUTERS[@]}"; do
  for other in "${ROUTERS[@]}" "${HOSTS[@]}"; do
    [[ "$other" == "$r" ]] && continue
    prefixes=$(labdata lan "$other")
    [[ " ${ROUTERS[*]} " == *" $other "* ]] && prefixes+=$'\n'"$(labdata loopback "$other")/32"
    for p in $prefixes; do
      # skip prefixes directly connected to r
      labdata lan "$r" | grep -qx "$p" && continue
      grep -q "\"$p\"" "$OUT/routes-ospf-$r.json" || miss+="$r:$p "
    done
  done
done
[[ -z "$miss" ]] && record T06 "Remote LANs + loopbacks learned dynamically (OSPF)" PASS "all expected O routes present" "$OUT/routes-r1.txt" \
                 || record T06 "Remote LANs + loopbacks learned dynamically (OSPF)" FAIL "missing: $miss"

# ---- T07 router-to-router connectivity --------------------------------------
hdr "Router connectivity"
i=7
for pair in "r1 r2" "r1 r3" "r2 r3"; do
  set -- $pair
  read -r _ _ _ peer_ip < <(labdata link "$1" "$2")
  f="$OUT/ping-$1-$2.txt"
  if nx "$1" ping -c 3 -W 1 "$peer_ip" > "$f" 2>&1; then
    record "T0$i" "$1 -> $2 directly connected ($peer_ip)" PASS "$(grep -o '[0-9]* packets received\|[0-9]*% packet loss' "$f" | tail -1)" "$f"
  else record "T0$i" "$1 -> $2 directly connected ($peer_ip)" FAIL "ping failed" "$f"; fi
  ((i++))
done
f="$OUT/ping-r1-loopbacks.txt"; : > "$f"; lb_ok=1
for r in r2 r3; do nx r1 ping -c 2 -W 1 -I "$(labdata loopback r1)" "$(labdata loopback "$r")" >> "$f" 2>&1 || lb_ok=0; done
(( lb_ok )) && record T10 "r1 loopback -> r2/r3 loopbacks (OSPF routes)" PASS "0% loss" "$f" \
            || record T10 "r1 loopback -> r2/r3 loopbacks (OSPF routes)" FAIL "loss" "$f"

# ---- T11-T14 end-to-end host tests ------------------------------------------
hdr "End-to-end connectivity (data plane only)"
pc1=$(labdata ip pc1); pc2=$(labdata ip pc2)
gw1=$(labdata gateway pc1); gw2=$(labdata gateway pc2)
for h in "${HOSTS[@]}"; do nx "$h" ip route > "$OUT/host-routes-$h.txt" 2>&1; done
f="$OUT/ping-pc1-pc2.txt"
nx pc1 ping -c 5 -W 1 "$pc2" > "$f" 2>&1 && record T11 "PC1 -> PC2 ping ($pc2)" PASS "$(grep -o '[0-9.]*% packet loss' "$f")" "$f" \
                                        || record T11 "PC1 -> PC2 ping ($pc2)" FAIL "$(grep -o '[0-9.]*% packet loss' "$f")" "$f"
f="$OUT/ping-pc2-pc1.txt"
nx pc2 ping -c 5 -W 1 "$pc1" > "$f" 2>&1 && record T12 "PC2 -> PC1 ping ($pc1)" PASS "$(grep -o '[0-9.]*% packet loss' "$f")" "$f" \
                                        || record T12 "PC2 -> PC1 ping ($pc1)" FAIL "$(grep -o '[0-9.]*% packet loss' "$f")" "$f"
f="$OUT/ping-remote-gateways.txt"
{ nx pc1 ping -c 2 -W 1 "$gw2" && nx pc2 ping -c 2 -W 1 "$gw1"; } > "$f" 2>&1 \
  && record T13 "Hosts reach remote subnet gateways" PASS "pc1->$gw2, pc2->$gw1" "$f" \
  || record T13 "Hosts reach remote subnet gateways" FAIL "see evidence" "$f"

# Host routing: the lab prefix must leave via eth1 (data plane), not eth0 (mgmt)
f="$OUT/route-get.txt"
{ nx pc1 ip route get "$pc2"; nx pc2 ip route get "$pc1"; } > "$f" 2>&1
if grep -q "via $gw1 dev eth1" "$f" && grep -q "via $gw2 dev eth1" "$f"; then
  record T14 "Host routing uses data-plane eth1 (not mgmt eth0)" PASS "pc1 via $gw1, pc2 via $gw2" "$f"
else record T14 "Host routing uses data-plane eth1 (not mgmt eth0)" FAIL "unexpected route" "$f"; fi

# ---- T15 traceroute path ------------------------------------------------------
hdr "Traceroute path verification"
r2r3=$(labdata link r2 r3); r3_on_r2r3=$(awk '{print $4}' <<< "$r2r3")
f="$OUT/traceroute-pc1-pc2.txt"
nx pc1 traceroute -n -w 1 -q 1 "$pc2" > "$f" 2>&1
if grep -q " $gw1 " "$f" && grep -q " $r3_on_r2r3 " "$f" && grep -q " $pc2 " "$f" && ! grep -q '192\.168\.121\.' "$f"; then
  record T15 "Traceroute PC1->PC2 = pc1>r2>r3>pc2 (direct R2-R3 link)" PASS "hops: $(awk 'NR>1{printf "%s ",$2}' "$f")" "$f"
else record T15 "Traceroute PC1->PC2 = pc1>r2>r3>pc2 (direct R2-R3 link)" FAIL "hops: $(awk 'NR>1{printf "%s ",$2}' "$f")" "$f"; fi
f="$OUT/traceroute-pc2-pc1.txt"
nx pc2 traceroute -n -w 1 -q 1 "$pc1" > "$f" 2>&1
grep -q " $pc1 " "$f" && ! grep -q '192\.168\.121\.' "$f" \
  && record T16 "Reverse traceroute PC2->PC1" PASS "hops: $(awk 'NR>1{printf "%s ",$2}' "$f")" "$f" \
  || record T16 "Reverse traceroute PC2->PC1" FAIL "hops: $(awk 'NR>1{printf "%s ",$2}' "$f")" "$f"

# ---- T17 data-plane interface counters ---------------------------------------
# Send 50 pings and prove they crossed r2 eth3 (PC1 LAN) and the r2-r3 link
read -r r2if _ r3if _ <<< "$r2r3"
cnt() { nx "$1" cat "/sys/class/net/$2/statistics/$3"; }
a1=$(cnt r2 "$r2if" tx_packets); b1=$(cnt r3 "$r3if" rx_packets); m1=$(cnt r2 eth0 tx_packets)
nx pc1 ping -q -c 50 -i 0.02 -W 1 "$pc2" > /dev/null 2>&1
a2=$(cnt r2 "$r2if" tx_packets); b2=$(cnt r3 "$r3if" rx_packets); m2=$(cnt r2 eth0 tx_packets)
f="$OUT/interface-counters.txt"
printf 'r2 %s tx: %s -> %s (+%s)\nr3 %s rx: %s -> %s (+%s)\nr2 eth0(mgmt) tx: %s -> %s (+%s)\n' \
  "$r2if" "$a1" "$a2" $((a2-a1)) "$r3if" "$b1" "$b2" $((b2-b1)) "$m1" "$m2" $((m2-m1)) > "$f"
if (( a2-a1 >= 50 && b2-b1 >= 50 )); then
  record T17 "50 pings crossed r2 $r2if -> r3 $r3if (interface counters)" PASS "+$((a2-a1)) tx / +$((b2-b1)) rx; mgmt +$((m2-m1))" "$f"
else record T17 "50 pings crossed r2 $r2if -> r3 $r3if (interface counters)" FAIL "+$((a2-a1)) tx / +$((b2-b1)) rx" "$f"; fi

# ---- T18 native netlab validation --------------------------------------------
hdr "netlab validate (native netlab test framework)"
f="$OUT/netlab-validate.txt"
# netlab uses 'docker exec -it' when stdin is a TTY; under a time limit that
# put the command in a background process group which the kernel stopped
# (SIGTTOU). run_bounded uses a new session + stdin=/dev/null + group kill.
(cd "$PROJECT_DIR" && run_bounded 300 "$NETLAB" validate) > "$f" 2>&1; vrc=$?
if (( vrc == 0 )) && grep -q 'SUCCESS' "$f"; then
  record T18 "netlab validate (topology.yml validate: section)" PASS "$(grep -iE 'tests? (passed|succeeded)|passed' "$f" | tail -1 | tr -s ' ' | cut -c1-80)" "$f"
elif (( vrc == 124 )); then
  # Killing a 'docker exec' client does not stop the process inside the container,
  # so end leftover vtysh CLI clients on the routers (exact name; never FRR daemons).
  for r in "${ROUTERS[@]}"; do nx "$r" pkill -x vtysh 2>/dev/null; done
  record T18 "netlab validate (topology.yml validate: section)" FAIL "timed out after 300 s (process group terminated, vtysh clients cleaned)" "$f"
else record T18 "netlab validate (topology.yml validate: section)" FAIL "rc=$vrc: $(tail -1 "$f" | cut -c1-70)" "$f"; fi

finish
