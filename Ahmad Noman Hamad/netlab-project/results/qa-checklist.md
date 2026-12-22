# Final QA Checklist

Generated 2026-11-28T11:16:57+00:00 by `scripts/qa-check.sh`. Each line was verified by execution.

**PASS 32 / FAIL 0**

| Requirement | Result | Evidence |
|---|---|---|
| Assigned netlab project is used (netlab 26.10 generated clab.yml) | **PASS** | `netlab version`, clab.yml header |
| Topology is valid (netlab create in a clean copy) | **PASS** | `netlab create` on a copy of topology.yml |
| All five devices are running | **PASS** | docker label containerlab=shiva |
| Router interfaces configured / IP addressing correct | **PASS** | test T02, T03 |
| OSPF neighbours operational (Full) | **PASS** | test T05 + live vtysh |
| Remote routes learned dynamically | **PASS** | test T06 |
| PC1 can reach PC2 (live) | **PASS** | docker exec ping |
| PC2 can reach PC1 (live) | **PASS** | docker exec ping |
| Connectivity uses the intended data plane | **PASS** | tests T14, T17 |
| Traceroute works (both directions) | **PASS** | tests T15, T16 |
| Full validation suite 18/18 PASS | **PASS** | results/test-summary.json |
| Native netlab validation passes | **PASS** | test T18 |
| Failover experiment works (traffic via R1 during failure) | **PASS** | /home/shiva/Ahmad-Netlab-Project/results/failover/latest-link/during-traceroute-pc1-pc2.txt |
| Failed link restored (direct path after recovery) | **PASS** | /home/shiva/Ahmad-Netlab-Project/results/failover/latest-link/after-r2-fib-pc2lan.txt |
| R2-R3 link currently up (live) | **PASS** | ip link on r2 |
| Silent-failure experiment measured | **PASS** | /home/shiva/Ahmad-Netlab-Project/results/failover/latest-silent/summary.json |
| Packet captures contain real packets | **PASS** | captures/*.pcap (tcpdump -r) |
| Critical scripts pass shellcheck | **PASS** | shellcheck -S warning |
| Pipeline run-all.sh completed all steps | **PASS** | logs/run-all-*.status |
| Controlled restart + redeploy verified | **PASS** | run-all 'controlled restart' + 'tests after restart' |
| Stale-lock decision logic (docker failure/busy/active/leftover/stale) | **PASS** | unit test of stale_lock_decision |
| Stale-lock recovery regression test passed (real reproduction) | **PASS** | results/stale-lock-regression.json (scripts/test-stale-lock.sh) |
| Lifecycle operations are serialised (shared flock) | **PASS** | start.sh blocks while lifecycle lock is held |
| No netlab.lock backups inside the submission directory | **PASS** | ls netlab.lock.* |
| Dashboard runs and shows live status | **PASS** | printf 0 | dashboard.sh |
| Dashboard header status line is clean (no leftover-lock text) | **PASS** | printf 0 | dashboard.sh |
| Academic identity colours (names bold bright red on a TTY, plain with NO_COLOR) | **PASS** | dashboard.sh in a pty via script(1) |
| Report PDF + DOCX exist and open | **PASS** | reports/ |
| Presentation PPTX opens (18 slides, notes) | **PASS** | presentation/ |
| Academic identity correct (no misspelled name, official fields present) | **PASS** | grep project files |
| Documentation files present | **PASS** | README, STUDY_GUIDE, DEMO_GUIDE, FINAL_STATUS, docs/ |
| No credentials / private keys in project files | **PASS** | grep for key/token patterns |
