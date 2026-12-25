#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# generate-diagrams.sh - build all network diagrams (PNG + SVG) from netlab's
# data model and measured results. Works whether or not the lab is running.
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
banner "Diagram generation"
need_netlab
"$DOT" -V >/dev/null 2>&1 || { blocked "Graphviz 'dot' not available (tools/dot)"; exit 3; }
D="$PROJECT_DIR/diagrams"; mkdir -p "$D"
refresh_nodes_json || die "netlab inspect failed"
"$PY" "$PROJECT_DIR/tools/gen_diagrams.py" "$NODES_JSON" "$RESULTS" "$D" || die "dot generation failed"
# netlab's own built-in graph output
(cd "$PROJECT_DIR" && "$NETLAB" create -o "graph:topology=diagrams/00-netlab-native-graph.dot" >/dev/null 2>&1) \
  && ok "netlab native graph (netlab create -o graph)"
rc=0
for f in "$D"/*.dot; do
  b="${f%.dot}"
  if "$DOT" -Tpng -Gdpi=150 "$f" -o "$b.png" 2>/dev/null && "$DOT" -Tsvg "$f" -o "$b.svg" 2>/dev/null; then
    ok "$(basename "$b").png / .svg"
  else err "failed to render $(basename "$f")"; rc=1; fi
done
exit $rc
