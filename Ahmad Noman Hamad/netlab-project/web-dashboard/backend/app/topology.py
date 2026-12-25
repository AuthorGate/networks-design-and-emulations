# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Topology model built from netlab's own data model (results/netlab-nodes.json,
produced by `netlab inspect --format json nodes`, the same file tools/labdata.py
uses). No interface name or address is hard-coded here."""
from __future__ import annotations

import heapq
import ipaddress
import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from . import config


class TopologyError(RuntimeError):
    pass


def _load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise TopologyError(f"cannot read netlab data model {path}: {e}") from e


def build(nodes_json: Path = config.NODES_JSON, costs: Optional[dict[str, dict[str, int]]] = None) -> dict[str, Any]:
    raw = _load(nodes_json)
    nodes, links, seen = [], [], set()
    for name in sorted(raw):
        if name not in config.NODES:
            continue
        n = raw[name]
        is_router = name in config.ROUTERS
        ifaces = []
        for i in n.get("interfaces", []):
            if not i.get("ipv4"):
                continue
            nb = (i.get("neighbors") or [{}])[0]
            ospf = i.get("ospf") or {}
            cost = (costs or {}).get(name, {}).get(i["ifname"])
            ifaces.append({
                "name": i["ifname"], "ip": i["ipv4"], "type": i.get("type"),
                "description": i.get("name"),
                "peer": {"node": nb.get("node"), "ifname": nb.get("ifname"), "ip": nb.get("ipv4")} if nb else None,
                "ospf": ({"area": ospf.get("area"), "passive": bool(ospf.get("passive")),
                          "network_type": ospf.get("network_type"), "cost": cost} if ospf else None),
                "gateway": (i.get("gateway") or {}).get("ipv4"),
            })
            if nb.get("node"):
                key = tuple(sorted((name, nb["node"])))
                if key not in seen:
                    seen.add(key)
                    a_first = key[0] == name
                    end_self = {"node": name, "ifname": i["ifname"], "ip": i["ipv4"]}
                    end_peer = {"node": nb["node"], "ifname": nb.get("ifname"), "ip": nb.get("ipv4")}
                    a, b = (end_self, end_peer) if a_first else (end_peer, end_self)
                    links.append({
                        "id": f"{key[0]}-{key[1]}", "a": a, "b": b, "type": i.get("type"),
                        "subnet": str(ipaddress.ip_interface(i["ipv4"]).network),
                        "ospf": bool(ospf) and not ospf.get("passive") and nb["node"] in config.ROUTERS
                                and name in config.ROUTERS,
                    })
        node = {
            "id": name, "kind": "router" if is_router else "host", "label": name.upper(),
            "mgmt_ip": (n.get("mgmt") or {}).get("ipv4"), "container": f"{config.CLAB_PREFIX}-{name}",
            "device": n.get("device"), "image": (n.get("box") or n.get("image")),
            "interfaces": ifaces,
        }
        if is_router:
            node["loopback"] = (n.get("loopback") or {}).get("ipv4")
            node["router_id"] = (n.get("ospf") or {}).get("router_id")
        else:
            node["gateway"] = next((x["gateway"] for x in ifaces if x.get("gateway")), None)
        nodes.append(node)
    # attach link costs (both directions) when known
    for l in links:
        for end in ("a", "b"):
            e = l[end]
            e["cost"] = (costs or {}).get(e["node"], {}).get(e["ifname"])
    any_router = next((raw[r] for r in config.ROUTERS if r in raw), {})
    ospf = any_router.get("ospf") or {}
    topo = {
        "source": str(nodes_json.relative_to(config.PROJECT_DIR)) if nodes_json.is_relative_to(config.PROJECT_DIR) else str(nodes_json),
        "nodes": nodes, "links": links,
        "ospf": {"area": ospf.get("area"), "hello": (ospf.get("timers") or {}).get("hello"),
                 "dead": (ospf.get("timers") or {}).get("dead")},
        "costs_source": "live: vtysh 'show ip ospf interface json'" if costs else None,
    }
    topo["paths"] = expected_paths(topo)
    return topo


def _graph(topo: dict, exclude: set[str] = frozenset()) -> dict[str, list[tuple[str, int]]]:
    g: dict[str, list[tuple[str, int]]] = {n["id"]: [] for n in topo["nodes"]}
    for l in topo["links"]:
        if l["id"] in exclude:
            continue
        a, b = l["a"], l["b"]
        g[a["node"]].append((b["node"], a.get("cost") or 10))
        g[b["node"]].append((a["node"], b.get("cost") or 10))
    return g


def shortest(topo: dict, src: str, dst: str, exclude: set[str] = frozenset()) -> list[str]:
    g = _graph(topo, exclude)
    dist, prev, pq = {src: 0}, {}, [(0, src)]
    while pq:
        d, u = heapq.heappop(pq)
        if u == dst:
            break
        if d > dist.get(u, 1 << 30):
            continue
        for v, w in g.get(u, []):
            # hosts do not transit traffic
            if v != dst and v in config.HOSTS:
                continue
            nd = d + w
            if nd < dist.get(v, 1 << 30):
                dist[v], prev[v] = nd, u
                heapq.heappush(pq, (nd, v))
    if dst not in dist:
        return []
    path = [dst]
    while path[-1] != src:
        path.append(prev[path[-1]])
    return path[::-1]


def expected_paths(topo: dict) -> dict[str, Any]:
    tl = "-".join(sorted(config.TEST_LINK))
    return {
        "primary": shortest(topo, "pc1", "pc2"),
        "backup": shortest(topo, "pc1", "pc2", {tl}),
        "test_link": tl,
        "note": "Computed with Dijkstra from the netlab topology and OSPF costs (default 10 if unknown). "
                "Live mode shows the path measured from the routers' FIBs and traceroute instead.",
    }


@lru_cache(maxsize=1)
def _cached(mtime: float) -> dict:
    return build()


def static() -> dict:
    try:
        m = config.NODES_JSON.stat().st_mtime
    except OSError as e:
        raise TopologyError(str(e)) from e
    return _cached(m)


def ip_to_node(topo: dict) -> dict[str, str]:
    m = {}
    for n in topo["nodes"]:
        for i in n["interfaces"]:
            m[i["ip"].split("/")[0]] = n["id"]
        if n.get("loopback"):
            m[n["loopback"].split("/")[0]] = n["id"]
    return m


def node(topo: dict, name: str) -> dict:
    for n in topo["nodes"]:
        if n["id"] == name:
            return n
    raise TopologyError(f"unknown node {name}")


def lan_of(topo: dict, host: str) -> Optional[str]:
    for i in node(topo, host)["interfaces"]:
        if i.get("type") != "p2p":
            return str(ipaddress.ip_interface(i["ip"]).network)
    return None


def link(topo: dict, a: str, b: str) -> dict:
    lid = "-".join(sorted((a, b)))
    for l in topo["links"]:
        if l["id"] == lid:
            return l
    raise TopologyError(f"no link {lid}")


def end_of(lnk: dict, node_name: str) -> dict:
    return lnk["a"] if lnk["a"]["node"] == node_name else lnk["b"]


def expected_peers(topo: dict, router: str) -> list[dict]:
    """OSPF neighbours a router should have: [{node, router_id, ifname}]"""
    rid = {n["id"]: n.get("router_id") for n in topo["nodes"]}
    out = []
    for l in topo["links"]:
        if not l["ospf"]:
            continue
        for me, peer in (("a", "b"), ("b", "a")):
            if l[me]["node"] == router:
                out.append({"node": l[peer]["node"], "router_id": rid.get(l[peer]["node"]), "ifname": l[me]["ifname"]})
    return out
