#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  test-stale-lock.sh - end-to-end regression test for stale netlab.lock
#  recovery (the "Fatal error in netlab: Cannot start another lab in the same
#  directory" failure seen after an Ubuntu reboot).
#
#  The conditions are REALLY reproduced against Docker/netlab (no mocks):
#    S1 active lab + lock          -> lock must NOT be touched
#    S2 zero containers + lock     -> raw 'netlab up' fails (reproduction),
#                                     Docker failure -> lock untouched,
#                                     start.sh backs lock up and redeploys
#    S3 exited containers + lock   -> state after a reboot; start.sh recovers
#    S4 partial deployment         -> 2 of 5 nodes stopped; start.sh recovers
#    S5 concurrent start.sh x2     -> serialised, single deployment
#    S6 lifecycle lock held        -> stop.sh times out, lab untouched
#    S7 dashboard option 1         -> recovers zero-container stale lock
#  Leaves the lab RUNNING. Output: results/stale-lock-regression.{json,md}
#  The report is checkpointed (atomically, fsync'ed) at every scenario
#  boundary with "status": running | interrupted | complete, so a run that is
#  cut short (Ctrl-C, killed, host power loss) leaves explicit, failing
#  evidence instead of silently leaving no report at all. Only a run that
#  reaches the end with zero failures is written with "ok": true.
#  Exit: 0 all checks PASS, 1 any FAIL, 3 blocked (no Docker access)
# =============================================================================
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
banner "Stale netlab.lock regression test"
need_netlab; need_cmd containerlab; need_docker; need_cmd flock
cd "$PROJECT_DIR" || exit 1
S="$PROJECT_DIR/scripts"
mkdir -p "$LOGS" "$RESULTS"
TS=$(date +%Y%m%d-%H%M%S)
TLOG="$LOGS/stale-lock-regression-$TS.log"
P=0; F=0; ROWS=""; JROWS=""; SCEN=""; DONE=""; STATUS=running
JSON="$RESULTS/stale-lock-regression.json"; MD="$RESULTS/stale-lock-regression.md"

pass() { ((P++)); ok "[$SCEN] $1"; ROWS+="| $SCEN | $1 | **PASS** |"$'\n'; JROWS+="{\"scenario\":\"$SCEN\",\"check\":\"${1//\"/\'}\",\"result\":\"PASS\"},"; }
fail() { ((F++)); err "[$SCEN] $1"; ROWS+="| $SCEN | $1 | **FAIL** |"$'\n'; JROWS+="{\"scenario\":\"$SCEN\",\"check\":\"${1//\"/\'}\",\"result\":\"FAIL\"},"; }
check() { local d="$1"; shift; if "$@" >/dev/null 2>&1; then pass "$d"; else fail "$d"; fi; }
scenario() {
  [[ -n "$SCEN" ]] && DONE+="\"$SCEN\","
  write_report running
  SCEN="$1"; hdr "$1: $2"; printf '\n===== %s: %s (%s)\n' "$1" "$2" "$(ts)" >> "$TLOG"
}

# Write results/stale-lock-regression.{json,md} atomically (temp file + rename
# in the same directory) and flush them and the log to disk.
# Usage: write_report running|interrupted|complete
write_report() {
  local st="$1" okv=false tj tm
  [[ "$st" == complete && $F == 0 ]] && okv=true
  tj=$(mktemp "$RESULTS/.stale-lock-regression.json.XXXXXX") || return 1
  tm=$(mktemp "$RESULTS/.stale-lock-regression.md.XXXXXX") || { rm -f -- "$tj"; return 1; }
  printf '{"generated":"%s","status":"%s","current_scenario":"%s","scenarios_completed":[%s],"log":"%s","pass":%d,"fail":%d,"ok":%s,"checks":[%s]}\n' \
    "$(date -Is)" "$st" "$SCEN" "${DONE%,}" "${TLOG#"$PROJECT_DIR"/}" "$P" "$F" "$okv" "${JROWS%,}" > "$tj"
  {
    echo "# Stale netlab.lock regression test"; echo
    echo "Generated $(date -Is) by \`scripts/test-stale-lock.sh\` (real Docker/netlab, no mocks)."
    echo "Full log: \`${TLOG#"$PROJECT_DIR"/}\`. Lock backups: \`$LOCK_BACKUP_DIR\`."
    echo; echo "**Run status: $st** - **PASS $P / FAIL $F**"; echo
    echo "| Scenario | Check | Result |"; echo "|---|---|---|"; printf '%s' "$ROWS"
  } > "$tm"
  chmod 0664 -- "$tj" "$tm"
  mv -f -- "$tj" "$JSON" && mv -f -- "$tm" "$MD"
  sync -- "$JSON" "$MD" "$TLOG" 2>/dev/null || true
}
on_exit() {
  local rc=$?
  if [[ "$STATUS" != complete ]]; then
    write_report interrupted
    err "Regression run did not complete (exit $rc, scenario ${SCEN:-none}) - report marked 'interrupted'"
  fi
}
trap on_exit EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Run a command, keep its full output in the log and in $OUT, its status in $RC
runlog() {
  printf '$ %s\n' "$*" >> "$TLOG"
  OUT=$("$@" 2>&1); RC=$?
  printf '%s\n[exit %s]\n' "$OUT" "$RC" >> "$TLOG"
}
show() { printf '%s\n' "$OUT" | grep -E "$1" | sed 's/^/      | /'; }

lock_sig()   { stat -c '%i:%Y:%s' -- "$NETLAB_LOCK" 2>/dev/null || echo absent; }
n_backups()  { find "$LOCK_BACKUP_DIR" -maxdepth 1 -name 'netlab.lock.*' ! -name '*.info' 2>/dev/null | wc -l; }
probe()      { lab_probe || { blocked "docker query failed: $LAB_PROBE_ERR"; exit 3; }; }
all_running(){ probe; (( LAB_RUNNING == ${#NODES[@]} && LAB_TOTAL == ${#NODES[@]} )); }
ping_ok()    { refresh_nodes_json >/dev/null 2>&1; nx pc1 ping -c3 -W2 "$(labdata ip pc2)" && nx pc2 ping -c3 -W2 "$(labdata ip pc1)"; }
state()      { probe; info "state: $LAB_TOTAL containers ($LAB_RUNNING running, $LAB_EXITED exited), netlab.lock $([[ -e $NETLAB_LOCK ]] && echo present || echo absent)"; }
stop_nodes() { local n; for n in "$@"; do docker stop -t 2 "$(cname "$n")" >/dev/null; done; }
# zero containers but lock left behind (what containerlab destroy / a crash leaves)
make_zero_container_stale_lock() {
  containerlab destroy -t clab.yml --cleanup </dev/null >> "$TLOG" 2>&1
}
# Bring the lab up as test pre-condition
ensure_up() { all_running || "$S/start.sh" >> "$TLOG" 2>&1; all_running; }

info "Full log: ${TLOG#"$PROJECT_DIR"/}"
info "Lock backups directory (outside project): $LOCK_BACKUP_DIR"

# ---------------------------------------------------------------- S1 ----------
scenario S1 "active lab: lock must never be removed"
ensure_up || { err "precondition: lab could not be started"; exit 1; }
state
sig0=$(lock_sig); b0=$(n_backups)
check "lab running with netlab.lock present" test -f "$NETLAB_LOCK"
runlog bash -c "source '$S/lib.sh'; recover_stale_lock; rc=\$?; echo \"decision=\$LOCK_DECISION rc=\$rc\"; exit \$rc"
show 'decision=|ACTIVE'
check "recover_stale_lock refuses an active lock (rc=1, decision=active)" bash -c "[[ $RC == 1 ]] && grep -q 'decision=active' <<<\"\$1\"" _ "$OUT"
runlog "$S/start.sh"
show 'already running'
check "start.sh on running lab: exit 0, 'already running'" bash -c "[[ $RC == 0 ]] && grep -q 'already running' <<<\"\$1\"" _ "$OUT"
check "active lock unchanged (inode/mtime/size)" test "$(lock_sig)" = "$sig0"
check "no backup created for active lock" test "$(n_backups)" -eq "$b0"

# ---------------------------------------------------------------- S2 ----------
scenario S2 "zero containers + stale netlab.lock (reproduce, then recover)"
make_zero_container_stale_lock
state
check "reproduced: 0 lab containers and netlab.lock present" bash -c "[[ $LAB_TOTAL == 0 && -f '$NETLAB_LOCK' ]]"
runlog "$S/status.sh" -q
show 'STOPPED'
check "header status is exactly 'STOPPED' (no leftover-lock message), exit 1" bash -c "[[ $RC == 1 && \"\$1\" == STOPPED ]]" _ "$OUT"
runlog "$NETLAB" up --no-config
show 'Fatal error'
check "reproduced: raw 'netlab up' fails with 'Cannot start another lab'" bash -c "[[ $RC != 0 ]] && grep -q 'Cannot start another lab in the same directory' <<<\"\$1\"" _ "$OUT"
sig0=$(lock_sig); b0=$(n_backups)
runlog env DOCKER_HOST=unix:///nonexistent/docker.sock bash -c "source '$S/lib.sh'; recover_stale_lock; rc=\$?; echo \"decision=\$LOCK_DECISION rc=\$rc\"; exit \$rc"
show 'decision=|BLOCKED'
check "Docker query failure: recovery refused (rc=3), lock untouched" bash -c "[[ $RC == 3 && '$(lock_sig)' == '$sig0' ]]"
runlog env DOCKER_HOST=unix:///nonexistent/docker.sock "$S/start.sh"
check "Docker query failure: start.sh blocked (exit 3), lock untouched" bash -c "[[ $RC == 3 && '$(lock_sig)' == '$sig0' && $(n_backups) == $b0 ]]"
runlog "$S/start.sh"
show 'Pre-flight|Docker: |STALE|backed up|Lab .* is up|Fatal'
check "start.sh recovered automatically (exit 0)" test "$RC" -eq 0
check "no 'Cannot start another lab' error" bash -c "! grep -q 'Cannot start another lab' <<<\"\$1\"" _ "$OUT"
check "stale lock backed up (exactly one new backup)" test "$(n_backups)" -eq $((b0 + 1))
newest=$(find "$LOCK_BACKUP_DIR" -maxdepth 1 -name 'netlab.lock.*' ! -name '*.info' -printf '%T@ %p\n' | sort -n | tail -1 | cut -d' ' -f2-)
info "newest backup: $newest"; sed 's/^/      | /' "$newest.info" 2>/dev/null
check "backup + .info sidecar exist, outside the submission directory" bash -c "[[ -f '$newest' && -f '$newest.info' && '$newest' != '$PROJECT_DIR'/* ]]"
check "all 5 nodes running" all_running
check "PC1 <-> PC2 ping after recovery" ping_ok
check "new netlab.lock written by netlab up" test -f "$NETLAB_LOCK"

# ---------------------------------------------------------------- S3 ----------
scenario S3 "exited containers + lock (state after an Ubuntu reboot)"
stop_nodes "${NODES[@]}"; state
check "reproduced: 5 exited containers, 0 running, lock present" bash -c "[[ $LAB_EXITED == 5 && $LAB_RUNNING == 0 && -f '$NETLAB_LOCK' ]]"
runlog "$S/status.sh" -q
show 'STOPPED'
check "header status is exactly 'STOPPED' with exited containers, exit 1" bash -c "[[ $RC == 1 && \"\$1\" == STOPPED ]]" _ "$OUT"
runlog "$S/start.sh"
show 'Docker: |leftover|removed|STALE|backed up|Lab .* is up|Fatal'
check "start.sh recovered automatically (exit 0)" test "$RC" -eq 0
check "no 'Cannot start another lab' error" bash -c "! grep -q 'Cannot start another lab' <<<\"\$1\"" _ "$OUT"
check "all 5 nodes running" all_running
check "PC1 <-> PC2 ping after recovery" ping_ok

# ---------------------------------------------------------------- S4 ----------
scenario S4 "partial deployment (r3 + pc2 stopped)"
stop_nodes r3 pc2; state
check "reproduced: 3 running, 2 exited" bash -c "[[ $LAB_RUNNING == 3 && $LAB_EXITED == 2 ]]"
runlog "$S/start.sh"
show 'Docker: |leftover|removed|Lab .* is up|Fatal'
check "start.sh recovered partial lab (exit 0)" test "$RC" -eq 0
check "all 5 nodes running" all_running
check "PC1 <-> PC2 ping after recovery" ping_ok

# ---------------------------------------------------------------- S5 ----------
scenario S5 "two concurrent start.sh runs from a stopped lab"
stop_nodes "${NODES[@]}"; state
o1=$(mktemp "${TMPDIR:-/tmp}/shiva-s5a.XXXXXX"); o2=$(mktemp "${TMPDIR:-/tmp}/shiva-s5b.XXXXXX")
"$S/start.sh" >"$o1" 2>&1 & p1=$!
sleep 1
"$S/start.sh" >"$o2" 2>&1 & p2=$!
wait "$p1"; r1=$?; wait "$p2"; r2=$?
{ echo "--- start.sh #1 (exit $r1)"; cat "$o1"; echo "--- start.sh #2 (exit $r2)"; cat "$o2"; } >> "$TLOG"
grep -hE 'Another lifecycle|already running|Lab .* is up' "$o1" "$o2" | sed 's/^/      | /'
check "both start.sh runs exit 0" bash -c "[[ $r1 == 0 && $r2 == 0 ]]"
check "second run waited on the lifecycle lock" grep -q 'Another lifecycle operation is running' "$o2"
check "exactly one deployment (second run: 'already running')" grep -q 'already running' "$o2"
check "no 'Cannot start another lab' error" bash -c "! grep -qh 'Cannot start another lab' '$o1' '$o2'"
check "exactly 5 lab containers, all running" all_running
for f in "$o1" "$o2"; do [[ "$f" == "${TMPDIR:-/tmp}"/shiva-s5?.* && -f "$f" && ! -L "$f" ]] && rm -f -- "$f"; done

# ---------------------------------------------------------------- S6 ----------
scenario S6 "lifecycle lock held by another operation"
flock "$LIFECYCLE_LOCK" sleep 10 & holder=$!
sleep 1
runlog env SHIVA_LIFECYCLE_WAIT=3 "$S/stop.sh"
show 'Another lifecycle|Timed out'
check "stop.sh waits and times out (exit 1) instead of running concurrently" bash -c "[[ $RC == 1 ]] && grep -q 'Timed out' <<<\"\$1\"" _ "$OUT"
check "lab untouched while lock was held" all_running
kill "$holder" 2>/dev/null; wait "$holder" 2>/dev/null

# ---------------------------------------------------------------- S7 ----------
scenario S7 "dashboard option 1 with zero containers + stale lock"
make_zero_container_stale_lock; state
b0=$(n_backups)
check "reproduced: 0 containers, lock present" bash -c "[[ $LAB_TOTAL == 0 && -f '$NETLAB_LOCK' ]]"
runlog bash -c "printf '1\n\n0\n' | NO_COLOR=1 '$PROJECT_DIR/dashboard.sh'"
show 'Status:|\$ .*start.sh|STALE|backed up|Lab .* is up|Completed successfully|Finished with|Fatal'
check "dashboard showed STOPPED before option 1" grep -q 'Status: ● STOPPED' <<<"$OUT"
check "dashboard header line is exactly 'Lab: shiva   Status: ● STOPPED'" grep -qE '^   Lab: shiva   Status: ● STOPPED   [0-9]{2}:[0-9]{2}:[0-9]{2}$' <<<"$OUT"
check "dashboard header line is exactly 'Lab: shiva   Status: ● RUNNING (5/5)'" grep -qE '^   Lab: shiva   Status: ● RUNNING \(5/5\)   [0-9]{2}:[0-9]{2}:[0-9]{2}$' <<<"$OUT"
check "dashboard header has no leftover-lock explanation" bash -c "! grep -q 'leftover netlab.lock' <<<\"\$1\"" _ "$OUT"
check "start log still reports the stale-lock recovery" grep -q 'netlab.lock is STALE' <<<"$OUT"
check "NO_COLOR output contains no ANSI escape sequences" bash -c "! grep -q \$'\\e' <<<\"\$1\"" _ "$OUT"
check "dashboard option 1 'Completed successfully'" grep -q 'Completed successfully' <<<"$OUT"
check "dashboard shows RUNNING (5/5) afterwards" grep -q 'RUNNING (5/5)' <<<"$OUT"
check "no 'Cannot start another lab' error" bash -c "! grep -q 'Cannot start another lab' <<<\"\$1\"" _ "$OUT"
check "stale lock backed up by dashboard run" test "$(n_backups)" -eq $((b0 + 1))
check "all 5 nodes running" all_running
check "PC1 <-> PC2 ping after recovery" ping_ok
check "no lock backups inside the submission directory" bash -c "! compgen -G '$PROJECT_DIR/netlab.lock.*' >/dev/null"

# ---------------------------------------------------------------- report ------
DONE+="\"$SCEN\","; STATUS=complete
write_report complete
"$PY" -m json.tool "$JSON" >/dev/null || { err "invalid JSON written"; F=$((F+1)); STATUS=running; }
hdr "Summary"; echo "PASS $P  FAIL $F  -> ${MD#"$PROJECT_DIR"/}"
lab_containers
(( F == 0 ))
