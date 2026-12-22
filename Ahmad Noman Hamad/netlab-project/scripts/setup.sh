#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  setup.sh - prepare the Sh!Va lab environment (idempotent, no sudo used)
#   * creates the project Python virtual environment (.venv) if missing
#   * installs pinned Python dependencies (netlab 26.10, ansible-core, ...)
#   * checks containerlab, Docker access, graphviz, tcpdump
#   * runs `netlab create` to validate topology.yml and generate all files
#   * regenerates the IP addressing tables from netlab's data model
# =============================================================================
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
banner "Environment setup"
rc=0

hdr "Python virtual environment"
need_cmd python3
if [[ ! -x "$VENV/bin/pip" ]]; then
  info "Creating $VENV"
  if python3 -m venv "$VENV" 2>/dev/null; then
    ok "venv created with ensurepip"
  else
    # Ubuntu without python3-venv: bootstrap pip from Ubuntu's signed
    # python3-pip-whl package (downloaded without root, unpacked locally)
    warn "ensurepip unavailable - using Ubuntu python3-pip-whl package"
    # remove only a half-created venv at exactly <project>/.venv
    if [[ -n "${PROJECT_DIR:-}" && "$PROJECT_DIR" == /* && "${VENV:?}" == "$PROJECT_DIR/.venv" && -d "$VENV" && ! -L "$VENV" ]]; then
      rm -rf -- "$VENV"
    fi
    python3 -m venv --without-pip "$VENV" || die "cannot create venv"
    deb_dir="$HOME/.local/debs"; mkdir -p "$deb_dir"
    whl=$(ls "$deb_dir"/extracted/usr/share/python-wheels/pip-*.whl 2>/dev/null | head -1)
    if [[ -z "$whl" ]]; then
      (cd "$deb_dir" && apt-get download python3-pip-whl >/dev/null) || die "apt-get download failed"
      dpkg -x "$deb_dir"/python3-pip-whl_*.deb "$deb_dir/extracted"
      whl=$(ls "$deb_dir"/extracted/usr/share/python-wheels/pip-*.whl | head -1)
    fi
    "$VENV/bin/python" "$whl/pip" install -q "$whl" || die "pip bootstrap failed"
  fi
fi
ok "pip: $("$VENV/bin/pip" --version | cut -d' ' -f1-2)"

hdr "Python packages (requirements.txt)"
if "$VENV/bin/pip" install -q -r "$PROJECT_DIR/requirements.txt"; then
  ok "$("$NETLAB" version | head -1)"
  ok "$("$VENV/bin/ansible" --version | head -1)"
else
  err "pip install failed"; rc=1
fi

hdr "Lab platform"
if command -v containerlab >/dev/null; then
  ok "containerlab $(containerlab version 2>/dev/null | awk '/version:/ {print $2}')"
else blocked "containerlab not installed (https://containerlab.dev/install/)"; rc=3; fi
groups | grep -qw clab_admins && ok "user is in clab_admins" || { blocked "user not in clab_admins"; rc=3; }
if docker_ok; then ok "Docker socket accessible ($(docker version --format '{{.Server.Version}}'))"
else
  blocked "Docker socket NOT accessible for $USER - fix once with:"
  blocked "    sudo usermod -aG docker $USER && newgrp docker"
  rc=3
fi

hdr "Optional tools"
command -v tcpdump >/dev/null && ok "tcpdump $(tcpdump --version 2>&1 | head -1 | awk '{print $3}')" || warn "tcpdump missing (PCAP summaries)"
if "$DOT" -V >/dev/null 2>&1; then ok "graphviz: $("$DOT" -V 2>&1 | grep -o 'version [0-9.]*')"
else warn "graphviz not available - see docs/ENVIRONMENT_NOTES.md"; fi
command -v shellcheck >/dev/null || [[ -x "$HOME/.local/gv/usr/bin/shellcheck" ]] && ok "shellcheck available" || warn "shellcheck missing"

hdr "netlab create (validate topology + generate configuration)"
if (cd "$PROJECT_DIR" && "$NETLAB" create topology.yml); then
  ok "netlab generated clab.yml, Ansible inventory and node_files/"
  refresh_nodes_json && "$PY" "$PROJECT_DIR/tools/gen_addressing.py" "$NETLAB" "$RESULTS" \
    && ok "IP addressing tables refreshed"
else
  err "netlab create failed"; rc=1
fi

echo
case $rc in
  0) ok "Setup complete - start the lab with scripts/start.sh";;
  3) blocked "Setup finished with BLOCKED items (see above)";;
  *) err "Setup finished with errors";;
esac
exit $rc
