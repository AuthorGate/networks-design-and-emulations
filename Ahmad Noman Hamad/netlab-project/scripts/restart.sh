#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# restart.sh - controlled restart of the Sh!Va lab: stop.sh then start.sh.
# Holds the shared lifecycle lock for the whole restart so no other start/stop
# can run in between (the child scripts inherit the lock).
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
lifecycle_lock restart.sh
"$PROJECT_DIR/scripts/stop.sh" || exit $?
"$PROJECT_DIR/scripts/start.sh" "$@"
