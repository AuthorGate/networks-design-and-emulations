#!/usr/bin/env python3
# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Export the real topology (netlab data model + OSPF costs read live from FRR
when the lab is running) to frontend/src/data/topology.json, so Simulation Mode
works offline with the project's actual interfaces and addresses."""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config, topology  # noqa: E402

costs = {}
for r in config.ROUTERS:
    try:
        out = subprocess.run(["docker", "exec", f"{config.CLAB_PREFIX}-{r}", "vtysh", "-c", "show ip ospf interface json"],
                             capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL).stdout
        for ifn, v in (json.loads(out).get("interfaces") or {}).items():
            costs.setdefault(r, {})[ifn] = v.get("cost")
    except Exception:
        pass
topo = topology.build(costs=costs or None)
topo["exported"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
topo["costs_source"] = ("read live from FRR (vtysh 'show ip ospf interface json') at export time" if costs
                        else "lab not running at export time: costs unknown, simulation assumes FRR default 10")
dest = config.WEB_DIR / "frontend" / "src" / "data" / "topology.json"
dest.write_text(json.dumps(topo, indent=2) + "\n")
print(f"wrote {dest} (costs: {'live' if costs else 'unknown'})")
