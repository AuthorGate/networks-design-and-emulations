# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Live state collector for the running containerlab lab.

Every POLL_INTERVAL seconds it reads (with fixed, allowlisted commands):
  * container states                     docker ps (label containerlab=shiva)
  * router interfaces / qdiscs / FIBs    ip -j link, tc -j qdisc, ip -j route
  * OSPF neighbours                      vtysh 'show ip ospf neighbor json'
  * host interfaces                      ip -j link / addr
and derives link status, OSPF adjacency status and the forwarding path
(walking the routers' kernel FIBs hop by hop). A separate loop runs a real
traceroute PC1 -> PC2. Changes between polls become OBSERVED events.

Nothing is assumed: an element is reported 'up' only when the data proves it;
missing data is reported as 'unknown'.
"""
from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Optional

from . import config, topology
from .hub import hub
from .runner import dexec, run, safe_token, vtysh


def _sections(text: str) -> dict[str, str]:
    out, cur, buf = {}, None, []
    for line in text.splitlines():
        if line.startswith("@@"):
            if cur:
                out[cur] = "\n".join(buf)
            cur, buf = line[2:].strip(), []
        else:
            buf.append(line)
    if cur:
        out[cur] = "\n".join(buf)
    return out


def _j(s: Optional[str], default: Any) -> Any:
    try:
        return json.loads(s) if s and s.strip() else default
    except ValueError:
        return default


def _nexthop(routes: list) -> Optional[dict]:
    """Normalise `ip -j route show <prefix>` output to {gateway, dev, connected, ecmp}."""
    if not routes:
        return None
    r = routes[0]
    if r.get("nexthops"):
        hops = r["nexthops"]
        return {"gateway": hops[0].get("gateway"), "dev": hops[0].get("dev"), "connected": False,
                "ecmp": [h.get("gateway") for h in hops], "protocol": r.get("protocol"), "metric": r.get("metric")}
    return {"gateway": r.get("gateway"), "dev": r.get("dev"), "connected": not r.get("gateway"),
            "ecmp": None, "protocol": r.get("protocol"), "metric": r.get("metric")}


def fmt_nh(nh: Optional[dict]) -> str:
    if not nh:
        return "no route"
    if nh.get("connected"):
        return f"directly connected dev {nh.get('dev')}"
    return f"via {nh.get('gateway')} dev {nh.get('dev')}"


class Collector:
    def __init__(self) -> None:
        self.topo: Optional[dict] = None
        self.costs: dict[str, dict[str, int]] = {}
        self.state: dict[str, Any] = {"ts": None, "ok": False, "lab": {"status": "UNKNOWN"}}
        self.prev: Optional[dict] = None
        self.traceroute: Optional[dict] = None
        self.last_success: Optional[float] = None
        self.last_error: Optional[str] = None
        self._task: Optional[asyncio.Task] = None
        self._tr_task: Optional[asyncio.Task] = None
        self.paused_reason: Optional[str] = None      # e.g. during lab teardown
        self.wake = asyncio.Event()

    # ------------------------------------------------------------------ setup
    def load_topology(self) -> dict:
        self.topo = topology.build(costs=self.costs or None)
        return self.topo

    def start(self) -> None:
        self.load_topology()
        self._task = asyncio.create_task(self._loop(), name="collector")
        self._tr_task = asyncio.create_task(self._tr_loop(), name="traceroute")

    async def stop(self) -> None:
        for t in (self._task, self._tr_task):
            if t:
                t.cancel()
        for t in (self._task, self._tr_task):
            if t:
                try:
                    await t
                except (asyncio.CancelledError, Exception):
                    pass

    def poke(self) -> None:
        self.wake.set()

    # ------------------------------------------------------------------ loops
    async def _loop(self) -> None:
        while True:
            try:
                await self.poll_once()
            except asyncio.CancelledError:
                raise
            except Exception as e:  # never let the loop die
                self.last_error = f"collector error: {e}"
                self.state = {**self.state, "ok": False, "error": self.last_error, "ts": time.time()}
                hub.publish({"type": "state", "state": self.public_state()})
            self.wake.clear()
            try:
                await asyncio.wait_for(self.wake.wait(), config.POLL_INTERVAL)
            except asyncio.TimeoutError:
                pass

    async def _tr_loop(self) -> None:
        while True:
            try:
                if self.state.get("lab", {}).get("status") == "RUNNING" and not self.paused_reason:
                    await self.run_traceroute()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self.traceroute = {"ok": False, "error": str(e), "ts": time.time()}
            await asyncio.sleep(6)

    # ------------------------------------------------------------------ probes
    async def containers(self) -> tuple[bool, dict[str, str], str]:
        r = await run(["docker", "ps", "-a", "--filter", f"label=containerlab={config.LAB_NAME}",
                       "--format", "{{.Names}}\t{{.State}}\t{{.Status}}"], config.T_EXEC)
        if not r.ok:
            return False, {}, (r.err or r.out).strip()[:300]
        states = {}
        for line in r.out.splitlines():
            parts = line.split("\t")
            if len(parts) >= 2 and parts[0].startswith(config.CLAB_PREFIX + "-"):
                states[parts[0][len(config.CLAB_PREFIX) + 1:]] = parts[1]
        return True, states, ""

    def _router_script(self) -> str:
        lans = [safe_token(topology.lan_of(self.topo, h)) for h in config.HOSTS]
        parts = ["echo @@LINK; ip -j link show", "echo @@QDISC; tc -j qdisc show 2>/dev/null"]
        for h, p in zip(config.HOSTS, lans):
            parts.append(f"echo @@ROUTE_{h}; ip -j route show {p}")
        parts.append("echo @@NBR; timeout 4 vtysh -c 'show ip ospf neighbor json'")
        return "; ".join(parts)

    async def poll_router(self, r: str) -> dict:
        res = await dexec(r, ["sh", "-c", self._router_script()], config.T_EXEC)
        if not res.ok:
            return {"ok": False, "error": (res.err or res.out).strip()[:200]}
        s = _sections(res.out)
        links = {l["ifname"]: l for l in _j(s.get("LINK"), []) if isinstance(l, dict)}
        qd = _j(s.get("QDISC"), [])
        netem = {q.get("dev") for q in qd if isinstance(q, dict) and q.get("kind") == "netem"}
        ifs = {}
        for name, l in links.items():
            if name == "lo" or not config.IFNAME_RE.match(name):
                continue
            flags = l.get("flags", [])
            ifs[name] = {"admin": "UP" if "UP" in flags else "DOWN", "oper": l.get("operstate", "UNKNOWN"),
                         "lower_up": "LOWER_UP" in flags, "netem": name in netem}
        nbr_raw = _j(s.get("NBR"), {}).get("neighbors", {})
        nbrs = {}
        for rid, lst in nbr_raw.items():
            lst = lst if isinstance(lst, list) else [lst]
            for x in lst:
                nbrs[rid] = {"state": x.get("nbrState", "?"), "iface": (x.get("ifaceName") or "").split(":")[0],
                             "address": x.get("ifaceAddress"), "uptime": x.get("upTime"),
                             "dead": x.get("deadTime")}
        fib = {h: _nexthop(_j(s.get(f"ROUTE_{h}"), [])) for h in config.HOSTS}
        return {"ok": True, "ifaces": ifs, "neighbors": nbrs, "fib": fib}

    async def poll_host(self, h: str) -> dict:
        res = await dexec(h, ["sh", "-c", "echo @@LINK; ip -j link show eth1; echo @@ADDR; ip -j -4 addr show eth1"],
                          config.T_EXEC)
        if not res.ok:
            return {"ok": False, "error": (res.err or res.out).strip()[:200]}
        s = _sections(res.out)
        l = (_j(s.get("LINK"), []) or [{}])[0]
        a = (_j(s.get("ADDR"), []) or [{}])[0]
        addrs = [f"{x['local']}/{x['prefixlen']}" for x in a.get("addr_info", []) if x.get("family") == "inet"]
        flags = l.get("flags", [])
        return {"ok": True, "ifaces": {"eth1": {"admin": "UP" if "UP" in flags else "DOWN",
                                                "oper": l.get("operstate", "UNKNOWN"), "addrs": addrs,
                                                "lower_up": "LOWER_UP" in flags, "netem": False}}}

    async def read_costs(self) -> None:
        costs: dict[str, dict[str, int]] = {}
        for r in config.ROUTERS:
            res = await vtysh(r, "show ip ospf interface json")
            d = _j(res.out, {}) if res.ok else {}
            for ifn, v in (d.get("interfaces") or {}).items():
                if isinstance(v, dict) and "cost" in v:
                    costs.setdefault(r, {})[ifn] = v["cost"]
        if costs and costs != self.costs:
            self.costs = costs
            self.load_topology()
            hub.publish({"type": "topology", "topology": self.topo})

    # ------------------------------------------------------------------ main poll
    async def poll_once(self) -> dict:
        assert self.topo is not None
        t0 = time.time()
        dok, cstates, derr = await self.containers()
        running = {n for n, s in cstates.items() if s == "running"}
        st: dict[str, Any] = {"ts": t0, "ok": dok, "nodes": {}, "routers": {}, "hosts": {}, "links": {},
                              "adjacencies": [], "path": None}
        if not dok:
            st["lab"] = {"status": "BLOCKED", "running": 0, "total": len(config.NODES), "error": derr}
        else:
            n = len(running & set(config.NODES))
            status = "RUNNING" if n == len(config.NODES) else ("DEGRADED" if n else "STOPPED")
            st["lab"] = {"status": status, "running": n, "total": len(config.NODES)}
        for nn in config.NODES:
            st["nodes"][nn] = {"container": cstates.get(nn, "absent"), "running": nn in running}

        if dok and running and not self.paused_reason:
            routers = [r for r in config.ROUTERS if r in running]
            hosts = [h for h in config.HOSTS if h in running]
            results = await asyncio.gather(*[self.poll_router(r) for r in routers],
                                           *[self.poll_host(h) for h in hosts])
            for name, res in zip(routers + hosts, results):
                (st["routers"] if name in config.ROUTERS else st["hosts"])[name] = res
            if not self.costs and st["lab"]["status"] == "RUNNING":
                try:
                    await self.read_costs()
                except Exception:
                    pass
        self._derive(st)
        if dok:
            self.last_success = time.time()
            self.last_error = None if not self.paused_reason else self.last_error
        else:
            self.last_error = derr
        st["poll_ms"] = round((time.time() - t0) * 1000, 1)
        st["observed"] = time.time()        # events carry the time the observation completed
        self._diff(self.prev, st)
        self.prev, self.state = st, st
        hub.publish({"type": "state", "state": self.public_state()})
        return st

    # ------------------------------------------------------------------ derive
    def _iface(self, st: dict, node: str, ifn: str) -> Optional[dict]:
        src = st["routers"] if node in config.ROUTERS else st["hosts"]
        d = src.get(node) or {}
        return (d.get("ifaces") or {}).get(ifn) if d.get("ok") else None

    def _derive(self, st: dict) -> None:
        st.setdefault("links", {})
        topo = self.topo
        rid_to_node = {n.get("router_id"): n["id"] for n in topo["nodes"] if n.get("router_id")}
        # adjacencies
        adj = []
        for r in config.ROUTERS:
            rd = st["routers"].get(r) or {}
            for p in topology.expected_peers(topo, r):
                state = "unknown"
                if rd.get("ok"):
                    nb = rd["neighbors"].get(p["router_id"])
                    state = nb["state"].split("/")[0] if nb else "Down"
                adj.append({"router": r, "peer": p["node"], "peer_router_id": p["router_id"],
                            "ifname": p["ifname"], "state": state})
        st["adjacencies"] = adj
        full = {(a["router"], a["peer"]) for a in adj if a["state"] == "Full"}
        st["ospf"] = {"full": len(full), "expected": len(adj),
                      "per_router": {r: sum(1 for a in adj if a["router"] == r and a["state"] == "Full")
                                     for r in config.ROUTERS}}
        # links
        for l in topo["links"]:
            a, b = l["a"], l["b"]
            ia, ib = self._iface(st, a["node"], a["ifname"]), self._iface(st, b["node"], b["ifname"])
            reasons, status = [], "unknown"
            if not (st["nodes"][a["node"]]["running"] and st["nodes"][b["node"]]["running"]):
                status = "down" if st["lab"].get("status") in ("RUNNING", "DEGRADED") else "unknown"
                reasons.append("endpoint container not running")
            elif ia is None or ib is None:
                reasons.append("interface data unavailable")
            else:
                down = [f"{e['node']} {e['ifname']} admin {i['admin']}/oper {i['oper']}"
                        for e, i in ((a, ia), (b, ib)) if i["admin"] != "UP" or i["oper"] not in ("UP", "UNKNOWN")]
                netem = [f"{e['node']} {e['ifname']} netem (100% loss)" for e, i in ((a, ia), (b, ib)) if i["netem"]]
                if down:
                    status, reasons = "down", down
                elif netem:
                    status, reasons = "degraded", netem
                else:
                    status = "up"
                if l["ospf"] and status == "up":
                    adj_ok = (a["node"], b["node"]) in full and (b["node"], a["node"]) in full
                    if not adj_ok:
                        status = "degraded"
                        reasons.append("interfaces up but OSPF adjacency not Full (possible silent failure)")
            adjs = [x["state"] for x in adj if {x["router"], x["peer"]} == {a["node"], b["node"]}]
            st["links"][l["id"]] = {"status": status, "reasons": reasons, "ospf": adjs}
        # forwarding path from FIBs
        st["path"] = {"forward": self.fib_path(st, "pc1", "pc2"), "reverse": self.fib_path(st, "pc2", "pc1")}

    def fib_path(self, st: dict, src: str, dst: str) -> dict:
        topo = self.topo
        ipmap = topology.ip_to_node(topo)
        gw = topology.node(topo, src).get("gateway")
        gw_ip = gw.split("/")[0] if gw else None
        cur = ipmap.get(gw_ip) if gw_ip else None
        hops = [src]
        hop_detail = []
        if not st["nodes"].get(src, {}).get("running"):
            return {"nodes": hops, "complete": False, "reason": f"{src} not running", "hops": []}
        for _ in range(6):
            if not cur:
                return {"nodes": hops, "complete": False, "reason": "next hop unknown", "hops": hop_detail}
            hops.append(cur)
            if cur == dst:
                return {"nodes": hops, "complete": True, "hops": hop_detail}
            rd = st["routers"].get(cur)
            if not rd or not rd.get("ok"):
                return {"nodes": hops, "complete": False, "reason": f"no data from {cur}", "hops": hop_detail}
            nh = rd["fib"].get(dst)
            hop_detail.append({"node": cur, "nexthop": nh, "text": fmt_nh(nh)})
            if not nh:
                return {"nodes": hops, "complete": False, "reason": f"{cur} has no route", "hops": hop_detail}
            cur = dst if nh.get("connected") else ipmap.get(nh.get("gateway"))
            if cur in hops:
                return {"nodes": hops + [cur], "complete": False, "reason": "forwarding loop", "hops": hop_detail}
        return {"nodes": hops, "complete": False, "reason": "too many hops", "hops": hop_detail}

    # ------------------------------------------------------------------ events
    def _diff(self, a: Optional[dict], b: dict) -> None:
        if a is None:
            hub.event("collector_start", f"Live collector connected: lab {b['lab'].get('status')} "
                      f"({b['lab'].get('running', 0)}/{b['lab'].get('total', 5)})", severity="info")
            return
        ts = b.get("observed") or b["ts"]
        if a["lab"].get("status") != b["lab"].get("status"):
            hub.event("lab_status", f"Lab status {a['lab'].get('status')} -> {b['lab'].get('status')}", ts=ts,
                      severity="ok" if b["lab"].get("status") == "RUNNING" else "warn")
        for n in config.NODES:
            x, y = a["nodes"][n]["container"], b["nodes"][n]["container"]
            if x != y:
                hub.event("container", f"{n.upper()} container {x} -> {y}", node=n, ts=ts,
                          severity="ok" if y == "running" else "warn")
        for kind in ("routers", "hosts"):
            for n, d in b[kind].items():
                pd = a[kind].get(n)
                if not (d.get("ok") and pd and pd.get("ok")):
                    continue
                for ifn, i in d["ifaces"].items():
                    p = pd["ifaces"].get(ifn)
                    if not p:
                        continue
                    if (p["admin"], p["oper"]) != (i["admin"], i["oper"]):
                        up = i["admin"] == "UP" and i["oper"] == "UP"
                        hub.event("iface_up" if up else "iface_down",
                                  f"{n.upper()} {ifn}: admin {p['admin']}->{i['admin']}, oper {p['oper']}->{i['oper']}",
                                  node=n, ts=ts, severity="ok" if up else "error", data={"ifname": ifn})
                    if p["netem"] != i["netem"]:
                        hub.event("netem_on" if i["netem"] else "netem_off",
                                  f"{n.upper()} {ifn}: tc netem 100% loss {'applied' if i['netem'] else 'removed'}",
                                  node=n, ts=ts, severity="error" if i["netem"] else "ok", data={"ifname": ifn})
                if kind == "routers":
                    for h in config.HOSTS:
                        x, y = pd["fib"].get(h), d["fib"].get(h)
                        if fmt_nh(x) != fmt_nh(y):
                            lan = topology.lan_of(self.topo, h)
                            hub.event("fib_change", f"{n.upper()} FIB route to {lan} ({h.upper()} LAN): "
                                      f"{fmt_nh(x)} -> {fmt_nh(y)}", node=n, ts=ts, severity="warn",
                                      data={"dst": h, "from": fmt_nh(x), "to": fmt_nh(y)})
        pa = {(x["router"], x["peer"]): x["state"] for x in a.get("adjacencies", [])}
        for x in b.get("adjacencies", []):
            old = pa.get((x["router"], x["peer"]))
            if old and old != x["state"] and "unknown" not in (old, x["state"]):
                kind = "ospf_full" if x["state"] == "Full" else "ospf_down" if old == "Full" else "ospf_state"
                hub.event(kind,
                          f"{x['router'].upper()}: OSPF neighbour {x['peer'].upper()} ({x['peer_router_id']}) "
                          f"{old} -> {x['state']}", node=x["router"], ts=ts,
                          severity={"ospf_full": "ok", "ospf_down": "error"}.get(kind, "info"),
                          data={"peer": x["peer"], "from": old, "to": x["state"]})
        fa, fb = (a.get("path") or {}).get("forward") or {}, (b.get("path") or {}).get("forward") or {}
        if fa.get("nodes") != fb.get("nodes") and fb.get("nodes"):
            hub.event("path_change", "Forwarding path PC1->PC2 (from FIBs): "
                      f"{' > '.join(x.upper() for x in fa.get('nodes') or [])} -> "
                      f"{' > '.join(x.upper() for x in fb['nodes'])}{'' if fb.get('complete') else ' (incomplete)'}",
                      ts=ts, severity="warn", data={"from": fa.get("nodes"), "to": fb["nodes"]})

    # ------------------------------------------------------------------ traceroute
    async def run_traceroute(self, src: str = "pc1", dst: str = "pc2") -> dict:
        topo = self.topo
        dst_ip = safe_token(topology.node(topo, dst)["interfaces"][0]["ip"].split("/")[0])
        res = await dexec(src, ["traceroute", "-n", "-w", "1", "-q", "1", "-m", "6", dst_ip], config.T_TRACEROUTE)
        ipmap = topology.ip_to_node(topo)
        hops = []
        for line in res.out.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2 and parts[0].isdigit():
                ip = parts[1] if parts[1] != "*" else None
                hops.append({"ttl": int(parts[0]), "ip": ip, "node": ipmap.get(ip) if ip else None,
                             "rtt_ms": float(parts[2]) if len(parts) >= 3 and parts[2].replace(".", "").isdigit() else None})
        nodes = [src] + [h["node"] or "?" for h in hops]
        tr = {"ok": res.ok and bool(hops) and hops[-1]["ip"] == dst_ip, "ts": time.time(), "src": src, "dst": dst,
              "hops": hops, "nodes": nodes, "raw": res.out[-2000:], "error": None if res.ok else (res.err or "")[:200]}
        if src == "pc1" and dst == "pc2":
            prev = self.traceroute
            self.traceroute = tr
            if prev and prev.get("ok") and tr["ok"] and prev["nodes"] != tr["nodes"]:
                hub.event("traceroute_change", "Traceroute PC1->PC2 path: "
                          f"{' > '.join(x.upper() for x in prev['nodes'])} -> {' > '.join(x.upper() for x in nodes)}",
                          ts=tr["ts"], severity="warn", data={"from": prev["nodes"], "to": nodes})
            hub.publish({"type": "traceroute", "traceroute": tr})
        return tr

    # ------------------------------------------------------------------ public
    def public_state(self) -> dict:
        return {**self.state, "last_success": self.last_success, "last_error": self.last_error,
                "traceroute": self.traceroute, "paused": self.paused_reason}


collector = Collector()
