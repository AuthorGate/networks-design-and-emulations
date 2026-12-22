#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  run-all.sh - full evidence pipeline (run once Docker access is available)
#    start -> test -> failover (link, with capture) -> failover (silent)
#    -> capture -> controlled restart test -> collect -> diagrams
#  Each step's exit status is recorded in logs/run-all-<ts>.status; the lab is
#  left RUNNING at the end.
# =============================================================================
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
S="$PROJECT_DIR/scripts"
mkdir -p "$LOGS"; ST="$LOGS/run-all-$(date +%Y%m%d-%H%M%S).status"
banner "Full pipeline"
need_docker

step() {
  local name="$1"; shift
  hdr "STEP: $name"
  "$@"; local rc=$?
  local s=PASS; (( rc == 3 )) && s=BLOCKED; (( rc != 0 && rc != 3 )) && s=FAIL
  printf '%s\t%s\t%s\t%s\n' "$(ts)" "$name" "$s" "$*" | tee -a "$ST"
  return 0
}

step "start lab"               "$S/start.sh"
step "validation tests"        "$S/test.sh"
step "failover link mode"      "$S/failover.sh" --mode link --capture
step "failover silent mode"    "$S/failover.sh" --mode silent
step "packet capture"          "$S/capture.sh" -d 20
step "controlled restart"      "$S/restart.sh"
step "tests after restart"     "$S/test.sh"
step "collect results"         "$S/collect-results.sh"
step "diagrams"                "$S/generate-diagrams.sh"
hdr "Pipeline summary"; column -t -s $'\t' "$ST"
