#!/usr/bin/env bash
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# prepare-checkout.sh - run once after cloning or copying this folder to Linux.
# Windows cannot store executable bits or symbolic links, so this script
# restores both. Existing files and links are never overwritten.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
find . -name '*.sh' -not -path './.venv/*' -exec chmod +x {} +
chmod +x tools/dot
link() { [[ -e "$2" || -L "$2" ]] || ln -s "$1" "$2"; }
link live-20261128-102111        results/evidence/live-latest
link 20261201-121955-link        results/failover/latest-link
link 20261201-121859-silent      results/failover/latest-silent
link 20261201-122313-analysis.md captures/latest-analysis.md
echo "Ready: $PWD  (next: ./scripts/setup.sh)"
