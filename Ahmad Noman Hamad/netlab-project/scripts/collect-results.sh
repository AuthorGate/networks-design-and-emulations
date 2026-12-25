#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  collect-results.sh - gather project evidence into results/ and configurations/
#   * software versions and environment (always)
#   * netlab-generated artefacts -> configurations/generated/ (always)
#   * live state (containers, interfaces, OSPF, routes, running configs) when
#     the lab is running; otherwise recorded as BLOCKED/not running
#   * results/evidence-index.md listing every evidence file and its origin
# =============================================================================
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
banner "Collecting project evidence"
need_netlab
cd "$PROJECT_DIR" || exit 1
STAMP=$(date +%Y%m%d-%H%M%S)
EVD="$RESULTS/evidence"; mkdir -p "$EVD" configurations/generated configurations/running

hdr "Software versions"
{
  echo "# Collected $(date -Is) by scripts/collect-results.sh"
  echo "OS: $(. /etc/os-release; echo "$PRETTY_NAME")   Kernel: $(uname -r)   Arch: $(uname -m)"
  echo "netlab: $("$NETLAB" version | head -1)"
  echo "ansible: $("$VENV/bin/ansible" --version | head -1)"
  echo "python (venv): $("$PY" --version)"
  echo "containerlab: $(containerlab version 2>/dev/null | awk '/version:/ {print $2}')"
  echo "docker client: $(docker --version 2>/dev/null)"
  echo "docker server: $(docker version --format '{{.Server.Version}}' 2>/dev/null || echo 'not accessible by this user')"
  echo "tcpdump: $(tcpdump --version 2>&1 | head -1)"
  echo "graphviz: $("$DOT" -V 2>&1 | head -1)"
} > "$EVD/software-versions.txt"; ok "evidence/software-versions.txt"

hdr "netlab generated artefacts"
if docker_ok && lab_running; then
  info "Lab running: netlab locks the directory, using the files generated at deployment"
else
  "$NETLAB" create >/dev/null 2>&1 || warn "netlab create failed"
  "$NETLAB" create -o yaml=configurations/generated/netlab-transformed-topology.yml >/dev/null 2>&1
fi
# Refresh copies of netlab's generated directories. Only these three subdirectories of
# <project>/configurations/generated are ever removed, after validating the path.
GEN="${PROJECT_DIR:?}/configurations/generated"
if [[ "$GEN" == /*/configurations/generated && -d "$GEN" && ! -L "$GEN" ]]; then
  for d in node_files host_vars group_vars; do
    [[ -d "$GEN/$d" && ! -L "$GEN/$d" ]] && rm -rf -- "${GEN:?}/${d:?}"
  done
else
  die "unexpected generated-config path: $GEN"
fi
cp -r clab.yml hosts.yml ansible.cfg node_files host_vars group_vars topology.yml configurations/generated/ 2>/dev/null
"$NETLAB" report addressing > configurations/generated/netlab-report-addressing.txt 2>&1
refresh_nodes_json; cp "$NODES_JSON" configurations/generated/netlab-inspect-nodes.json
"$PY" tools/gen_addressing.py "$NETLAB" "$RESULTS" >/dev/null && ok "addressing tables refreshed"
ok "configurations/generated/ (clab.yml, Ansible inventory, node_files, data model)"

hdr "Live laboratory state"
if docker_ok && lab_running; then
  L="$EVD/live-$STAMP"; mkdir -p "$L"
  lab_containers > "$L/containers.txt"
  # shellcheck disable=SC2046  # word splitting of container IDs is intended
  docker inspect --format '{{.Name}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}n/a{{end}} started={{.State.StartedAt}}' \
    $(docker ps -q --filter "label=containerlab=$LAB_NAME") > "$L/container-health.txt"
  containerlab inspect -t clab.yml > "$L/containerlab-inspect.txt" 2>&1
  run_bounded 60 "$NETLAB" status > "$L/netlab-status.txt" 2>&1
  for n in "${NODES[@]}"; do
    nx "$n" ip -d addr show > "$L/interfaces-$n.txt" 2>&1
    nx "$n" ip route > "$L/kernel-routes-$n.txt" 2>&1
  done
  for r in "${ROUTERS[@]}"; do
    for c in "show ip ospf neighbor" "show ip ospf interface" "show ip ospf database" "show ip route" \
             "show ip ospf route" "show interface brief" "show version"; do
      echo "### $r# $c"; vty "$r" "$c"; echo
    done > "$L/frr-$r.txt" 2>&1
    vty "$r" "show running-config" > "configurations/running/$r-running.cfg" 2>&1
  done
  ln -sfn "live-$STAMP" "$EVD/live-latest"
  ok "live state -> results/evidence/live-$STAMP, running configs -> configurations/running/"
else
  warn "Lab not running or Docker not accessible - live state NOT collected"
  echo "$(date -Is) live state not collected: lab not running / no Docker access" >> "$EVD/collection-notes.txt"
fi

hdr "Evidence index"
{
  echo "# Evidence Index"
  echo; echo "Generated $(date -Is). Every file below was produced by executing project scripts;"
  echo "nothing is typed by hand. Origins: test.sh -> results/tests/, failover.sh -> results/failover/,"
  echo "capture.sh -> captures/, collect-results.sh -> results/evidence/ + configurations/."
  echo
  for d in results/tests results/failover results/evidence captures configurations/running diagrams; do
    [[ -d "$d" ]] || continue
    echo "## $d"; echo
    find "$d" -maxdepth 2 -type f -newermt '2000-01-01' -printf '- `%p` (%s bytes, %TY-%Tm-%Td %TH:%TM)\n' | sort | head -400
    echo
  done
} > "$RESULTS/evidence-index.md"
ok "results/evidence-index.md"
