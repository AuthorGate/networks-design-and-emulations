#!/usr/bin/env bash
# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
# =============================================================================
#  install.sh - install (or rebuild) the web dashboard. No sudo needed.
#    1. Node.js LTS in ~/.local/share/shiva-web-dashboard/node (SHA-256 verified)
#    2. backend venv web-dashboard/backend/.venv (separate from the project .venv)
#    3. frontend dependencies (npm ci) kept OUTSIDE the project directory and
#       linked as frontend/node_modules, so packaging / QA scans never see them
#    4. production build (frontend/dist) + unit tests
#  Usage: ./web-dashboard/install.sh [--refresh-topology]
# =============================================================================
set -euo pipefail
source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/common.sh"
NODE_VERSION="${SHIVA_NODE_VERSION:-v26.13.1}"
(( EUID != 0 )) || fail "run as your normal user, not root"
mkdir -p "$DATA_ROOT"

# ---- 1. Node.js (build-time only; the running dashboard needs only Python)
if [[ ! -x "$NODE_BIN/node" ]]; then
  say "installing Node.js $NODE_VERSION into $DATA_ROOT"
  tmp=$(mktemp -d "$DATA_ROOT/dl.XXXXXX")
  f="node-$NODE_VERSION-linux-x64.tar.xz"
  curl -fsSL -o "$tmp/$f" "https://nodejs.org/dist/$NODE_VERSION/$f"
  curl -fsSL -o "$tmp/SHASUMS256.txt" "https://nodejs.org/dist/$NODE_VERSION/SHASUMS256.txt"
  (cd "$tmp" && grep " $f\$" SHASUMS256.txt | sha256sum -c -) || fail "Node.js checksum mismatch"
  tar -xJf "$tmp/$f" -C "$DATA_ROOT"
  ln -sfn "$DATA_ROOT/node-$NODE_VERSION-linux-x64" "$DATA_ROOT/node"
  [[ "$tmp" == "$DATA_ROOT"/dl.* ]] && rm -rf -- "${tmp:?}"
fi
export PATH="$NODE_BIN:$PATH"
ok "node $(node -v), npm $(npm -v)"

# ---- 2. backend virtual environment
if [[ ! -x "$VENV/bin/python" ]]; then
  say "creating backend venv"
  python3 -m venv --without-pip "$VENV"
  if [[ -x "$PROJECT_DIR/.venv/bin/python" ]]; then
    "$PROJECT_DIR/.venv/bin/python" -m pip --python "$VENV/bin/python" install -q pip   # bootstrap only
  else
    "$VENV/bin/python" -m ensurepip -q || fail "cannot bootstrap pip (install python3-venv)"
  fi
fi
"$VENV/bin/python" -m pip install -q -r "$WEB_DIR/backend/requirements.txt"
ok "backend dependencies installed"

# ---- 3. frontend dependencies, outside the project tree
FE="$WEB_DIR/frontend"; NM="$DATA_ROOT/frontend/node_modules"
[[ -L "$FE/node_modules" ]] && rm -f -- "$FE/node_modules"
[[ -e "$FE/node_modules" ]] && fail "$FE/node_modules exists and is not a symlink - move it away first"
(cd "$FE" && npm ci --no-audit --no-fund --loglevel=error)
if [[ -d "$NM" ]]; then
  old="$NM.old.$$"; mv -- "$NM" "$old"
  [[ "$old" == "$DATA_ROOT"/frontend/node_modules.old.* ]] && rm -rf -- "${old:?}"
fi
mkdir -p "$DATA_ROOT/frontend"; mv -- "$FE/node_modules" "$NM"; ln -s "$NM" "$FE/node_modules"
ok "frontend dependencies in $NM"

# ---- optional: refresh the offline topology snapshot used by Simulation Mode
if [[ "${1:-}" == "--refresh-topology" ]]; then
  "$VENV/bin/python" "$WEB_DIR/backend/tools/export_topology.py"
fi

# ---- 4. build + tests
(cd "$FE" && npm run build --silent && npm test --silent)
(cd "$WEB_DIR/backend" && "$VENV/bin/python" -m pytest -q tests)
ok "web dashboard installed - start it with ./web-dashboard/start.sh"
