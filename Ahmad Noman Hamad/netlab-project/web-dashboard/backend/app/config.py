# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Central configuration. Every path is derived from the existing project layout
(the same conventions as scripts/lib.sh); nothing here is user-controllable at
request time."""
from __future__ import annotations

import os
import re
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parents[2]            # .../web-dashboard
PROJECT_DIR = WEB_DIR.parent                              # .../Ahmad-Netlab-Project
SCRIPTS_DIR = PROJECT_DIR / "scripts"
TOOLS_DIR = PROJECT_DIR / "tools"
RESULTS_DIR = PROJECT_DIR / "results"
FAILOVER_DIR = RESULTS_DIR / "failover"
CAPTURES_DIR = PROJECT_DIR / "captures"
NODES_JSON = RESULTS_DIR / "netlab-nodes.json"            # cached `netlab inspect` data model
PROJECT_INFO = PROJECT_DIR / "project-info.conf"
FRONTEND_DIST = WEB_DIR / "frontend" / "dist"

# Same state directory as scripts/lib.sh (outside the submission directory)
STATE_DIR = Path(os.environ.get("SHIVA_STATE_DIR")
                 or Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "shiva-netlab")
LIFECYCLE_LOCK = STATE_DIR / "lifecycle.lock"             # shared flock used by start/stop/restart.sh
LIFECYCLE_OWNER = STATE_DIR / "lifecycle.owner"
WEB_STATE_DIR = STATE_DIR / "web-dashboard"
TOKEN_FILE = WEB_STATE_DIR / "access-token"
AUDIT_LOG = WEB_STATE_DIR / "audit.log"
LINK_STATE_FILE = WEB_STATE_DIR / "link-state.json"

LAB_NAME = "shiva"
CLAB_PREFIX = f"clab-{LAB_NAME}"
ROUTERS = ("r1", "r2", "r3")
HOSTS = ("pc1", "pc2")
NODES = ROUTERS + HOSTS

# Link under test (same as scripts/failover.sh)
TEST_LINK = ("r2", "r3")

POLL_INTERVAL = float(os.environ.get("SHIVA_WEB_POLL", "2.0"))
AUTO_RESTORE = os.environ.get("SHIVA_WEB_AUTO_RESTORE", "1") == "1"
BIND_HOST = os.environ.get("SHIVA_WEB_HOST", "127.0.0.1")
BIND_PORT = int(os.environ.get("SHIVA_WEB_PORT", "8088"))
# Extra client networks allowed when the server is bound to a non-loopback
# address (comma separated CIDRs). Loopback is always allowed.
ALLOWED_CLIENT_NETS = [c.strip() for c in os.environ.get("SHIVA_WEB_ALLOWED_NETS", "").split(",") if c.strip()]

# Bounded timeouts (seconds) for every external operation
T_EXEC = 8
T_TRACEROUTE = 15
T_START = 900
T_STOP = 300
T_RESTART = 1200
T_EXPERIMENT = 240

NAME_RE = re.compile(r"^[a-z][a-z0-9]{0,15}$")
IFNAME_RE = re.compile(r"^eth[1-9][0-9]?$")               # data-plane only; never eth0 (mgmt)
IPV4_RE = re.compile(r"^(25[0-5]|2[0-4]\d|1?\d?\d)(\.(25[0-5]|2[0-4]\d|1?\d?\d)){3}$")
PREFIX_RE = re.compile(r"^(25[0-5]|2[0-4]\d|1?\d?\d)(\.(25[0-5]|2[0-4]\d|1?\d?\d)){3}/([0-9]|[12]\d|3[0-2])$")
RUN_ID_RE = re.compile(r"^\d{8}-\d{6}-(link|silent)$")


def read_project_info() -> dict[str, str]:
    """Parse project-info.conf (KEY="value" lines) without executing it."""
    info: dict[str, str] = {}
    try:
        for line in PROJECT_INFO.read_text(encoding="utf-8").splitlines():
            m = re.match(r'^([A-Z_]+)="(.*)"\s*$', line.strip())
            if m:
                info[m.group(1)] = m.group(2)
    except OSError:
        pass
    defaults = {
        "STUDENT_NAME": "Ahmad Noman Hamad",
        "MAJOR": "Network and Information Security", "UNIVERSITY": "An-Najah National University",
        "SUPERVISOR": "Dr. Jehad Hamamreh", "PROJECT_TITLE": "Sh!Va Network Automation Lab",
    }
    for k, v in defaults.items():
        info.setdefault(k, v)
    return info
