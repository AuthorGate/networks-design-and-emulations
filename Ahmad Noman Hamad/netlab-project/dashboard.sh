#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  Sh!Va Netlab Manager - interactive terminal dashboard
#  Every menu entry runs a real project script from scripts/ (no simulation).
# =============================================================================
set -uo pipefail
source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/scripts/lib.sh"
S="$PROJECT_DIR/scripts"

lab_state() {
  local st rc
  st=$("$S/status.sh" -q 2>/dev/null); rc=$?
  case $rc in
    0) printf '%s● %s%s' "$C_GRN" "$st" "$C_RST";;
    3) printf '%s● %s%s' "$C_MAG" "$st" "$C_RST";;
    *) printf '%s● %s%s' "$C_RED" "$st" "$C_RST";;
  esac
}

header() {
  # clear(1) emits escape sequences even into pipes: only clear a real terminal
  [[ -t 1 ]] && { clear 2>/dev/null || true; }
  printf '%s%s' "$C_CYN" "$C_BLD"
  cat <<'EOF'
  ╔══════════════════════════════════════════════════════════════════╗
  ║    ____  _     _ __     __                                       ║
  ║   / ___|| |__ | |\ \   / /_ _     Sh!Va Netlab Manager           ║
  ║   \___ \| '_ \| | \ \ / / _` |    Sh!Va Network Automation Lab   ║
  ║    ___) | | | |_|  \ V / (_| |                                   ║
  ║   |____/|_| |_(_)   \_/ \__,_|    netlab + containerlab + OSPF   ║
  ╚══════════════════════════════════════════════════════════════════╝
EOF
  printf '%s' "$C_RST"
  printf '   Developed by %s - %s\n' "$(hl_name "$STUDENT_NAME")" "$UNIVERSITY"
  printf '   %s - Supervisor: %s\n' "$MAJOR" "$(hl_name "$SUPERVISOR")"
  printf '   Lab: %s   Status: %s   %s%s%s\n' "$LAB_NAME" "$(lab_state)" "$C_DIM" "$(date '+%H:%M:%S')" "$C_RST"
}

menu() {
  cat <<EOF

  ${C_BLD}Laboratory${C_RST}                       ${C_BLD}Network views${C_RST}
   1) Start Network Laboratory        5) Show Network Topology
   2) Stop Network Laboratory         6) Show Device IP Addresses
   3) Restart Network Laboratory      7) Show Router Interfaces
   4) Show Laboratory Status          8) Show OSPF Neighbors
                                      9) Show Routing Tables
  ${C_BLD}Experiments${C_RST}                      ${C_BLD}Project${C_RST}
  10) Run Connectivity Tests         13) Collect Project Results
  11) Run Network Failover Experiment 14) Show Project Information
  12) Capture Network Traffic        15) Open Documentation
   0) Exit
EOF
}

run() {   # run a real script, show its exit status
  echo; printf '%s$ %s%s\n' "$C_DIM" "$*" "$C_RST"
  "$@"; local rc=$?
  case $rc in
    0) ok "Completed successfully";;
    3) blocked "Blocked (exit 3) - see message above";;
    *) err "Finished with exit code $rc";;
  esac
  return 0
}

confirm() { local a; read -rp "  $1 [y/N]: " a; [[ "$a" =~ ^[Yy]$ ]]; }
pause() { echo; read -rp "  Press Enter to return to the menu..." _; }

docs_menu() {
  local docs=(README.md docs/NETLAB_EXPLAINED.md
              results/test-summary.md results/ip-addressing.md)
  local i=1 d
  for d in "${docs[@]}"; do
    [[ -f "$PROJECT_DIR/$d" ]] && printf '   %d) %s\n' "$i" "$d" || printf '   %d) %s %s(not yet generated)%s\n' "$i" "$d" "$C_DIM" "$C_RST"
    ((i++))
  done
  read -rp "  Document number: " i
  [[ "$i" =~ ^[0-9]+$ ]] && (( i >= 1 && i <= ${#docs[@]} )) || { warn "invalid choice"; return; }
  d="$PROJECT_DIR/${docs[$((i-1))]}"
  [[ -f "$d" ]] || { warn "file not found"; return; }
  if command -v less >/dev/null; then less -R "$d"; else cat "$d"; fi
}

info_screen() {
  local sub   # wrap the long subtitle for an 80-column terminal
  sub=$(printf '%s\n' "$PROJECT_SUBTITLE" | fold -s -w 62 | sed -e 's/ *$//' -e '2,$s/^/             /')
  cat <<EOF

  ${C_BLD}Project${C_RST}    $PROJECT_TITLE
             $sub
  ${C_BLD}Student${C_RST}    $(hl_name "$STUDENT_NAME")
  ${C_BLD}Major${C_RST}      $MAJOR
  ${C_BLD}University${C_RST} $UNIVERSITY
  ${C_BLD}Supervisor${C_RST} $(hl_name "$SUPERVISOR")
  ${C_BLD}Branding${C_RST}   $PROJECT_BRANDING
  ${C_BLD}Assigned${C_RST}   netlab - https://github.com/ipspace/netlab (Ivan Pepelnjak & contributors)
  ${C_BLD}Topology${C_RST}   R1, R2, R3 (FRRouting, OSPF area 0) + PC1, PC2 (Linux)
  ${C_BLD}Directory${C_RST}  $PROJECT_DIR
EOF
  "$NETLAB" version 2>/dev/null | head -1 | sed 's/^/  /'
  containerlab version 2>/dev/null | awk '/version:/ {print "  containerlab " $2}'
}

while true; do
  header; menu
  read -rp "  Select option [0-15]: " choice || exit 0
  case "$choice" in
    1)  run "$S/start.sh";;
    2)  confirm "Stop the lab and remove its containers?" && run "$S/stop.sh";;
    3)  confirm "Restart the lab?" && run "$S/restart.sh";;
    4)  run "$S/status.sh";;
    5)  run "$S/show-topology.sh";;
    6)  echo; cat "$RESULTS/ip-addressing.md" 2>/dev/null || warn "run setup.sh first"
        docker_ok && lab_running && run "$S/show-interfaces.sh" pc1 pc2;;
    7)  run "$S/show-interfaces.sh" r1 r2 r3;;
    8)  run "$S/show-neighbors.sh";;
    9)  run "$S/show-routes.sh";;
    10) run "$S/test.sh";;
    11) echo "   a) link failure (carrier down)   b) silent failure (dead timer)"
        read -rp "  Mode [a/b]: " m
        case "$m" in a|A) run "$S/failover.sh" --mode link --capture;;
                     b|B) run "$S/failover.sh" --mode silent;;
                     *) warn "invalid mode";; esac;;
    12) read -rp "  Capture duration in seconds [20]: " d; d="${d:-20}"
        [[ "$d" =~ ^[0-9]+$ ]] && (( d >= 5 && d <= 300 )) && run "$S/capture.sh" -d "$d" || warn "enter 5-300";;
    13) run "$S/collect-results.sh";;
    14) info_screen;;
    15) docs_menu;;
    0|q|Q) echo "  Goodbye - Sh!Va"; exit 0;;
    *)  warn "Invalid option '$choice' - choose 0-15";;
  esac
  pause
done
