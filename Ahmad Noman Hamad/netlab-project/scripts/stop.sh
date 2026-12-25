#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  stop.sh - tear down ONLY this project's lab (netlab down)
#  Generated files (clab.yml, node_files, ...) are kept so the lab can be
#  redeployed or inspected. Never touches other containers or images.
#  Serialised with start.sh/restart.sh through the shared lifecycle lock; a
#  stale netlab.lock (no lab containers left) is backed up outside the project.
# =============================================================================
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
banner "Stopping laboratory '$LAB_NAME'"
need_netlab; need_docker
mkdir -p "$LOGS"; LOG="$LOGS/stop-$(date +%Y%m%d-%H%M%S).log"
cd "$PROJECT_DIR" || exit 1
lifecycle_lock stop.sh
migrate_legacy_lock_backups

lab_probe || { blocked "Docker query failed - not touching the lab or netlab.lock: $LAB_PROBE_ERR"; exit 3; }
if (( LAB_TOTAL == 0 )); then
  recover_stale_lock; rc=$?
  (( rc == 3 )) && exit 3
  ok "Lab '$LAB_NAME' is not running - nothing to stop"; exit 0
fi
wait_netlab_idle 180 || die "another netlab/containerlab process is still working on this project"
if "$NETLAB" down </dev/null 2>&1 | tee -a "$LOG"; then
  ok "netlab down completed"
else
  warn "netlab down failed - falling back to 'containerlab destroy -t clab.yml'"
  containerlab destroy -t clab.yml --cleanup 2>&1 | tee -a "$LOG" || die "destroy failed (see $LOG)"
fi
lab_probe || { blocked "Docker query failed after teardown: $LAB_PROBE_ERR"; exit 3; }
(( LAB_TOTAL == 0 )) || die "$LAB_TOTAL lab containers still present"
ok "All '$LAB_NAME' containers removed"
recover_stale_lock; rc=$?          # fallback path: netlab down did not unlock
(( rc == 0 )) || die "netlab.lock still present after teardown (decision: $LOCK_DECISION)"
