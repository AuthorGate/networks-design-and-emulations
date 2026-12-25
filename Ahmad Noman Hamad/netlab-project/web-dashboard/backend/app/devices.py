# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Device inspector: detailed, read-only live data for one lab node."""
from __future__ import annotations

import asyncio
import json
import re
import time
from typing import Any

from . import config, topology
from .collector import collector
from .runner import dexec, safe_token, vtysh

_SENSITIVE = re.compile(r"(password|secret|community|\bkey\b|key-string|authentication|enable\s+pass|snmp|token)", re.I)


def sanitize_config(text: str) -> str:
    out = []
    for line in text.splitlines():
        out.append(re.sub(r"^(\s*\S+).*$", r"\1 <redacted by dashboard>", line) if _SENSITIVE.search(line) else line)
    return "\n".join(out)


def _j(s: str, default: Any) -> Any:
    try:
        return json.loads(s) if s.strip() else default
    except ValueError:
        return default


async def router(name: str) -> dict:
    topo = collector.topo or topology.static()
    addr, link, ospf, nbr, routes, cfg = await asyncio.gather(
        dexec(name, ["ip", "-j", "-4", "addr", "show"]), dexec(name, ["ip", "-j", "link", "show"]),
        vtysh(name, "show ip ospf json"), vtysh(name, "show ip ospf neighbor json"),
        vtysh(name, "show ip route json"), vtysh(name, "show running-config"))
    if not addr.ok:
        return {"node": name, "reachable": False, "error": (addr.err or addr.out)[:300], "ts": time.time()}
    links = {l["ifname"]: l for l in _j(link.out, [])}
    ifaces = []
    for a in _j(addr.out, []):
        l = links.get(a["ifname"], {})
        ifaces.append({"name": a["ifname"], "addrs": [f"{x['local']}/{x['prefixlen']}" for x in a.get("addr_info", [])],
                       "oper": l.get("operstate", a.get("operstate")), "admin": "UP" if "UP" in l.get("flags", []) else "DOWN",
                       "mtu": a.get("mtu"), "mac": l.get("address"),
                       "role": "management (not touched)" if a["ifname"] == "eth0" else
                               ("loopback" if a["ifname"] == "lo" else "data plane")})
    o = _j(ospf.out, {})
    nb = []
    rid_to_node = {n.get("router_id"): n["id"] for n in topo["nodes"] if n.get("router_id")}
    for rid, lst in (_j(nbr.out, {}).get("neighbors") or {}).items():
        for x in (lst if isinstance(lst, list) else [lst]):
            nb.append({"router_id": rid, "node": rid_to_node.get(rid), "state": x.get("nbrState"),
                       "address": x.get("ifaceAddress"), "iface": x.get("ifaceName"), "uptime": x.get("upTime"),
                       "dead_time": x.get("deadTime")})
    rt = []
    for prefix, lst in _j(routes.out, {}).items():
        for r in lst:
            if not r.get("selected"):
                continue
            rt.append({"prefix": prefix, "protocol": r.get("protocol"), "distance": r.get("distance"),
                       "metric": r.get("metric"), "uptime": r.get("uptime"),
                       "nexthops": [{"ip": h.get("ip"), "iface": h.get("interfaceName"),
                                     "connected": bool(h.get("directlyConnected")), "fib": bool(h.get("fib"))}
                                    for h in r.get("nexthops", [])]})
    rt.sort(key=lambda r: tuple(int(x) for x in r["prefix"].split("/")[0].split(".")) + (int(r["prefix"].split("/")[1]),))
    st = collector.state.get("nodes", {}).get(name, {})
    tnode = topology.node(topo, name)
    return {"node": name, "kind": "router", "reachable": True, "ts": time.time(),
            "status": st.get("container", "unknown"), "mgmt_ip": tnode.get("mgmt_ip"), "loopback": tnode.get("loopback"),
            "router_id": o.get("routerId"), "ospf": {"area_count": o.get("attachedAreaCounter"),
                                                      "spf_last_ms": o.get("spfLastDurationMsecs"),
                                                      "spf_last_executed_ms_ago": o.get("spfLastExecutedMsecs"),
                                                      "hello_ms": None, "lsa_count": o.get("lsaExternalCounter")},
            "interfaces": ifaces, "neighbors": nb, "routes": rt,
            "running_config": sanitize_config(cfg.out) if cfg.ok else None,
            "expected": tnode}


async def host(name: str) -> dict:
    topo = collector.topo or topology.static()
    other = "pc2" if name == "pc1" else "pc1"
    other_ip = safe_token(topology.node(topo, other)["interfaces"][0]["ip"].split("/")[0])
    addr, link, routes, ping = await asyncio.gather(
        dexec(name, ["ip", "-j", "-4", "addr", "show"]), dexec(name, ["ip", "-j", "link", "show"]),
        dexec(name, ["ip", "-j", "route"]), dexec(name, ["ping", "-c", "3", "-W", "1", "-i", "0.3", other_ip], 10))
    if not addr.ok:
        return {"node": name, "reachable": False, "error": (addr.err or addr.out)[:300], "ts": time.time()}
    links = {l["ifname"]: l for l in _j(link.out, [])}
    ifaces = [{"name": a["ifname"], "addrs": [f"{x['local']}/{x['prefixlen']}" for x in a.get("addr_info", [])],
               "oper": links.get(a["ifname"], {}).get("operstate", a.get("operstate")),
               "admin": "UP" if "UP" in links.get(a["ifname"], {}).get("flags", []) else "DOWN",
               "mac": links.get(a["ifname"], {}).get("address"),
               "role": "management (not touched)" if a["ifname"] == "eth0" else
                       ("loopback" if a["ifname"] == "lo" else "data plane")} for a in _j(addr.out, [])]
    m = re.search(r"(\d+) packets transmitted, (\d+) (?:packets )?received.*?([\d.]+)% packet loss", ping.out, re.S)
    rtt = re.search(r"min/avg/max = ([\d.]+)/([\d.]+)/([\d.]+)", ping.out)
    tnode = topology.node(topo, name)
    st = collector.state.get("nodes", {}).get(name, {})
    return {"node": name, "kind": "host", "reachable": True, "ts": time.time(), "status": st.get("container", "unknown"),
            "mgmt_ip": tnode.get("mgmt_ip"), "lab_ip": tnode["interfaces"][0]["ip"],
            "lab_gateway": tnode.get("gateway"), "interfaces": ifaces, "routes": _j(routes.out, []),
            "connectivity": {"target": other, "target_ip": other_ip, "ok": ping.rc == 0,
                             "sent": int(m.group(1)) if m else None, "received": int(m.group(2)) if m else None,
                             "loss_pct": float(m.group(3)) if m else None,
                             "rtt_avg_ms": float(rtt.group(2)) if rtt else None, "raw": ping.out[-1500:]},
            "expected": tnode}


async def traceroute(name: str) -> dict:
    other = "pc2" if name == "pc1" else "pc1"
    return await collector.run_traceroute(name, other)
