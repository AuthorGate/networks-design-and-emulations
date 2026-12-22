#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# show-topology.sh - topology summary from netlab's data model (works even
# when the lab is stopped) plus containerlab's view when it is running
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need_netlab
banner "Network topology"
cat <<'ART'
                    +-----------+
                    |    R1     |   lo 10.0.0.1
                    +-----------+
                eth1 /         \ eth2
                    /           \
          eth1 +------+   eth2   +------+ eth1
               |  R2  |----------|  R3  |
               +------+ eth2     +------+
            eth3 |  (link under test)  | eth3
                 |                      |
            eth1 |                      | eth1
              +-----+                +-----+
              | PC1 |                | PC2 |
              +-----+                +-----+
ART
hdr "netlab addressing report (generated from topology.yml)"
(cd "$PROJECT_DIR" && "$NETLAB" report addressing 2>/dev/null) || cat "$RESULTS/ip-addressing.md"
if docker_ok && lab_running; then
  hdr "containerlab inspect"
  (cd "$PROJECT_DIR" && containerlab inspect -t clab.yml 2>/dev/null)
fi
