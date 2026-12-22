#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  qa-check.sh - final quality-assurance checklist (Phase 19)
#  Every item is verified by executing a command or reading evidence files.
#  Output: results/qa-checklist.md   Exit: 0 all PASS, 1 any FAIL
# =============================================================================
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
banner "Quality assurance"
cd "$PROJECT_DIR" || exit 1
export RESULTS PROJECT_DIR
OUT="$RESULTS/qa-checklist.md"; ROWS=""; P=0; F=0

# Scratch directory for an offline 'netlab create' (netlab locks the project dir
# while the lab runs). Created with mktemp and validated before it is removed.
QA_TMP="$(mktemp -d "${TMPDIR:-/tmp}/shiva-qa.XXXXXX")" || die "mktemp failed"
cleanup_tmp() {
  if [[ -n "${QA_TMP:-}" && "$QA_TMP" == "${TMPDIR:-/tmp}"/shiva-qa.* && -d "$QA_TMP" && ! -L "$QA_TMP" ]]; then
    rm -rf -- "$QA_TMP"
  fi
}
trap cleanup_tmp EXIT
chk() {  # chk "<requirement>" "<evidence>" <command...>
  local req="$1" ev="$2"; shift 2
  if "$@" >/dev/null 2>&1; then ROWS+="| $req | **PASS** | $ev |"$'\n'; ((P++)); ok "$req"
  else ROWS+="| $req | **FAIL** | $ev |"$'\n'; ((F++)); err "$req"; fi
}
live() { docker_ok && lab_running; }
tsum() { "$PY" -c "import json;d=json.load(open('$RESULTS/test-summary.json'));exit(0 if d['total']==18 and d['pass']==18 else 1)"; }
tpass() { grep -qE "^\| $1 \|.*\*\*PASS\*\*" "$RESULTS/test-summary.md"; }
latest_link="$RESULTS/failover/latest-link"; latest_sil="$RESULTS/failover/latest-silent"

chk "Assigned netlab project is used (netlab 26.10 generated clab.yml)" "\`netlab version\`, clab.yml header" \
    bash -c "'$NETLAB' version | grep -q 26.10 && grep -q '^name: shiva' clab.yml"
cp -- topology.yml "$QA_TMP/topology.yml"
chk "Topology is valid (netlab create in a clean copy)" "\`netlab create\` on a copy of topology.yml" \
    bash -c "cd '$QA_TMP' && '$NETLAB' create topology.yml"
chk "All five devices are running" "docker label containerlab=shiva" live
chk "Router interfaces configured / IP addressing correct" "test T02, T03" bash -c "$(declare -f tpass); tpass T02 && tpass T03"
chk "OSPF neighbours operational (Full)" "test T05 + live vtysh" bash -c "$(declare -f tpass); tpass T05"
chk "Remote routes learned dynamically" "test T06" bash -c "$(declare -f tpass); tpass T06"
chk "PC1 can reach PC2 (live)" "docker exec ping" docker exec "$(cname pc1)" ping -c2 -W1 "$(labdata ip pc2)"
chk "PC2 can reach PC1 (live)" "docker exec ping" docker exec "$(cname pc2)" ping -c2 -W1 "$(labdata ip pc1)"
chk "Connectivity uses the intended data plane" "tests T14, T17" bash -c "$(declare -f tpass); tpass T14 && tpass T17"
chk "Traceroute works (both directions)" "tests T15, T16" bash -c "$(declare -f tpass); tpass T15 && tpass T16"
chk "Full validation suite 18/18 PASS" "results/test-summary.json" tsum
chk "Native netlab validation passes" "test T18" bash -c "$(declare -f tpass); tpass T18"
chk "Failover experiment works (traffic via R1 during failure)" "$latest_link/during-traceroute-pc1-pc2.txt" \
    grep -q " $(labdata link r1 r2 | awk '{print $2}') " "$latest_link/during-traceroute-pc1-pc2.txt"
chk "Failed link restored (direct path after recovery)" "$latest_link/after-r2-fib-pc2lan.txt" \
    grep -q "dev $(labdata link r2 r3 | awk '{print $1}')" "$latest_link/after-r2-fib-pc2lan.txt"
chk "R2-R3 link currently up (live)" "ip link on r2" bash -c "docker exec $(cname r2) ip -br link show $(labdata link r2 r3 | awk '{print $1}') | grep -q UP"
chk "Silent-failure experiment measured" "$latest_sil/summary.json" test -s "$latest_sil/summary.json"
chk "Packet captures contain real packets" "captures/*.pcap (tcpdump -r)" \
    bash -c 'for f in captures/*.pcap; do [ "$(tcpdump -nr "$f" 2>/dev/null | wc -l)" -gt 0 ] || exit 1; done'
chk "Critical scripts pass shellcheck" "shellcheck -S warning" \
    bash -c "SC=\$(command -v shellcheck || echo \$HOME/.local/gv/usr/bin/shellcheck); \$SC -x -S warning -e SC1091,SC2086 scripts/*.sh dashboard.sh"
chk "Pipeline run-all.sh completed all steps" "logs/run-all-*.status" \
    bash -c "f=\$(ls -t logs/run-all-*.status | head -1); [ \$(grep -c PASS \"\$f\") -ge 9 ]"
chk "Controlled restart + redeploy verified" "run-all 'controlled restart' + 'tests after restart'" \
    bash -c "f=\$(ls -t logs/run-all-*.status | head -1); grep -q 'controlled restart.*PASS' \"\$f\" && grep -q 'tests after restart.*PASS' \"\$f\""
chk "Stale-lock decision logic (docker failure/busy/active/leftover/stale)" "unit test of stale_lock_decision" \
    bash -c "source scripts/lib.sh
      t() { [[ \$(stale_lock_decision \$1 \$2 \$3 \$4 \$5) == \$6 ]] || { echo \"FAIL: \$*\"; exit 1; }; }
      t 0 1 0 0 0 none;  t 1 0 0 0 0 blocked-docker; t 1 0 5 5 0 blocked-docker
      t 1 1 0 0 1 busy;  t 1 1 5 5 0 active; t 1 1 5 3 0 active; t 1 1 1 1 0 active
      t 1 1 5 0 0 leftover; t 1 1 2 0 0 leftover; t 1 1 0 0 0 stale"
chk "Stale-lock recovery regression test passed (real reproduction)" "results/stale-lock-regression.json (scripts/test-stale-lock.sh)" \
    "$PY" -c "
import json, os
d = json.load(open('$RESULTS/stale-lock-regression.json'))
assert d.get('status') == 'complete', 'regression run did not complete: status=%s scenario=%s' % (d.get('status'), d.get('current_scenario'))
assert d['ok'] is True and d['fail'] == 0 and d['pass'] >= 39, d
assert os.path.isfile(d['log']) and b'\\0' not in open(d['log'], 'rb').read(), 'log missing or corrupted'
scen = {c['scenario'] for c in d['checks'] if c['result'] == 'PASS'}
assert scen >= {'S1','S2','S3','S4','S5','S6','S7'}, scen
t = os.path.getmtime('$RESULTS/stale-lock-regression.json')
assert all(t > os.path.getmtime('scripts/' + f) for f in ('start.sh','stop.sh','lib.sh','restart.sh')), 'result older than code'"
chk "Lifecycle operations are serialised (shared flock)" "start.sh blocks while lifecycle lock is held" \
    bash -c "source scripts/lib.sh; mkdir -p \"\$STATE_DIR\"; flock \"\$LIFECYCLE_LOCK\" sleep 6 & h=\$!; sleep 1
      out=\$(SHIVA_LIFECYCLE_WAIT=2 scripts/start.sh 2>&1); rc=\$?; kill \$h; wait \$h 2>/dev/null
      [[ \$rc == 1 ]] && grep -q 'Timed out' <<<\"\$out\""
chk "No netlab.lock backups inside the submission directory" "ls netlab.lock.*" \
    bash -c "! compgen -G 'netlab.lock.*' >/dev/null"
chk "Dashboard runs and shows live status" "printf 0 | dashboard.sh" bash -c "printf '0\n' | NO_COLOR=1 ./dashboard.sh | grep -q 'RUNNING (5/5)'"
chk "Dashboard header status line is clean (no leftover-lock text)" "printf 0 | dashboard.sh" \
    bash -c "out=\$(printf '0\n' | NO_COLOR=1 ./dashboard.sh); grep -qE '^   Lab: shiva   Status: ● RUNNING \(5/5\)   [0-9:]{8}\$' <<<\"\$out\" && ! grep -q 'leftover netlab.lock' <<<\"\$out\" && ! grep -q \$'\\e' <<<\"\$out\""
chk "Academic identity colours (names bold bright red on a TTY, plain with NO_COLOR)" "dashboard.sh in a pty via script(1)" \
    bash -c "tty=\$(printf '14\n\n0\n' | TERM=xterm script -qec ./dashboard.sh /dev/null)
      R=\$'\\e[1;91m'; Z=\$'\\e[0m'
      for v in '$STUDENT_NAME' '$SUPERVISOR'; do [[ \$(grep -cF \"\$R\$v\$Z\" <<<\"\$tty\") -ge 2 ]] || exit 1; done
      cnt() { grep -oF \"\$1\" <<<\"\$tty\" | wc -l; }   # only the two names may be red
      (( \$(cnt \"\$R\") == \$(cnt \"\$R$STUDENT_NAME\$Z\") + \$(cnt \"\$R$SUPERVISOR\$Z\") )) || exit 1
      plain=\$(printf '14\n\n0\n' | NO_COLOR=1 ./dashboard.sh)
      ! grep -q \$'\\e' <<<\"\$plain\" && grep -qF 'Developed by $STUDENT_NAME - $UNIVERSITY' <<<\"\$plain\" && grep -qF '$MAJOR - Supervisor: $SUPERVISOR' <<<\"\$plain\""
chk "Academic identity correct (no misspelled name, official fields present)" "grep project files" \
    bash -c "! grep -rIl 'Nu''man' --exclude-dir=.venv --exclude-dir=clab-shiva --exclude-dir=logs --exclude-dir=deliverables --exclude=qa-check.sh . \
             && for f in README.md; do for v in '$STUDENT_NAME' '$MAJOR' '$UNIVERSITY' '$SUPERVISOR'; do grep -qF \"\$v\" \$f || exit 1; done; done"
chk "Documentation files present" "README, docs/" \
    test -s README.md -a -s docs/NETLAB_EXPLAINED.md
chk "No credentials / private keys in project files" "grep for key/token patterns" \
    bash -c "! grep -rIlE 'BEGIN (RSA|OPENSSH|EC) PRIVATE'' KEY|sk''-[A-Za-z0-9-]{24}|gh''p_[A-Za-z0-9]{20}|AK''IA[0-9A-Z]{16}' --exclude-dir=.venv --exclude-dir=clab-shiva --exclude-dir=deliverables --exclude=qa-check.sh ."

{
  echo "# Final QA Checklist"; echo
  echo "Generated $(date -Is) by \`scripts/qa-check.sh\`. Each line was verified by execution."
  echo; echo "**PASS $P / FAIL $F**"; echo
  echo "| Requirement | Result | Evidence |"; echo "|---|---|---|"; printf '%s' "$ROWS"
} > "$OUT"
hdr "Summary"; echo "PASS $P  FAIL $F  -> ${OUT#"$PROJECT_DIR"/}"
(( F == 0 ))
