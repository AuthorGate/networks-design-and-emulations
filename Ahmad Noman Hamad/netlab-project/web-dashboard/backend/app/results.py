# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Read-only access to the existing evidence produced by the project scripts:
results/failover/<run>/ (failover.sh + tools/analyze_failover.py),
results/test-summary.json (test.sh), results/qa-checklist.md (qa-check.sh),
results/stale-lock-regression.json and captures/*analysis.md.
Only files inside known directories with validated names are opened."""
from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Any, Optional

from . import config, topology


def _read(p: Path, limit: int = 400_000) -> Optional[str]:
    try:
        if not p.resolve().is_relative_to(config.PROJECT_DIR.resolve()):
            return None
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read(limit)
    except OSError:
        return None


def _json(p: Path) -> Any:
    t = _read(p)
    try:
        return json.loads(t) if t else None
    except ValueError:
        return None


def list_runs() -> list[dict]:
    runs = []
    if not config.FAILOVER_DIR.is_dir():
        return runs
    for d in sorted(config.FAILOVER_DIR.iterdir()):
        if d.is_symlink() or not d.is_dir() or not config.RUN_ID_RE.match(d.name):
            continue
        s = _json(d / "summary.json")
        if not s:
            continue
        runs.append(_flat(d.name, s))
    latest = {}
    for m in ("link", "silent"):
        try:
            latest[m] = (config.FAILOVER_DIR / f"latest-{m}").resolve().name
        except OSError:
            pass
    for r in runs:
        r["latest"] = latest.get(r["mode"]) == r["run"]
    return runs


def _flat(run: str, s: dict) -> dict:
    ph = s.get("phases", {})
    out = s.get("outage_windows") or []
    return {
        "run": run, "mode": run.rsplit("-", 1)[1],
        "packets_sent": s.get("packets_sent"), "packets_lost": s.get("packets_lost"),
        "loss_percent": s.get("loss_percent_total"), "probe_interval_ms": s.get("probe_interval_ms"),
        "outage_ms": round(sum(o.get("duration_ms_estimate") or 0 for o in out), 1) if out else 0.0,
        "ospf_detection_ms": s.get("ospf_neighbor_loss_detected_ms_after_link_down"),
        "route_switch_ms": s.get("route_switch_to_alternate_ms_after_link_down"),
        "fib_failover_ms": s.get("fib_switch_to_alternate_ms_after_link_down_ipmonitor"),
        "adjacency_restore_ms": s.get("ospf_adjacency_restored_ms_after_link_up"),
        "route_restore_ms": s.get("route_restored_to_direct_ms_after_link_up"),
        "fib_restore_ms": s.get("fib_restored_to_direct_ms_after_link_up_ipmonitor"),
        "normal_nexthop": s.get("normal_nexthop_r2_to_pc2_lan"),
        "failover_nexthop": s.get("failover_nexthop_r2_to_pc2_lan"),
        "before_avg_rtt_ms": ph.get("before", {}).get("avg_rtt_ms"),
        "during_avg_rtt_ms": ph.get("during", {}).get("avg_rtt_ms"),
        "after_avg_rtt_ms": ph.get("after", {}).get("avg_rtt_ms"),
        "duration_s": (s.get("events_offset_s") or {}).get("probe_end"),
    }


def _hops(text: Optional[str], ipmap: dict) -> list[dict]:
    hops = []
    for line in (text or "").splitlines()[1:]:
        p = line.split()
        if len(p) >= 2 and p[0].isdigit():
            hops.append({"ttl": int(p[0]), "ip": p[1], "node": ipmap.get(p[1])})
    return hops


def run_detail(run: str) -> Optional[dict]:
    if not config.RUN_ID_RE.match(run):
        return None
    d = config.FAILOVER_DIR / run
    s = _json(d / "summary.json")
    if not s:
        return None
    try:
        ipmap = topology.ip_to_node(topology.static())
    except topology.TopologyError:
        ipmap = {}
    phases = {}
    for ph in ("before", "during", "after"):
        tr = _read(d / f"{ph}-traceroute-pc1-pc2.txt")
        hops = _hops(tr, ipmap)
        phases[ph] = {
            "traceroute_pc1_pc2": tr, "path_nodes": ["pc1"] + [h["node"] or "?" for h in hops],
            "traceroute_pc2_pc1": _read(d / f"{ph}-traceroute-pc2-pc1.txt"),
            "r2_fib_pc2lan": (_read(d / f"{ph}-r2-fib-pc2lan.txt") or "").strip(),
            "ospf_neighbors": {r: _read(d / f"{ph}-ospf-neighbors-{r}.txt") for r in config.ROUTERS},
            "routes": {r: _read(d / f"{ph}-routes-{r}.txt") for r in config.ROUTERS},
        }
    # probe timeline (downsampled) for charts
    timeline = []
    t = _read(d / "probe.csv", 2_000_000)
    if t:
        rows = list(csv.DictReader(io.StringIO(t)))
        if rows:
            t0 = float(rows[0]["send_epoch"])
            for r in rows:
                timeline.append({"t": round(float(r["send_epoch"]) - t0, 3), "ok": r["status"] == "OK",
                                 "rtt": float(r["rtt_ms"]) if r.get("rtt_ms") else None})
    events = []
    e = _read(d / "events.csv")
    if e:
        rows = list(csv.DictReader(io.StringIO(e)))
        if rows:
            t0 = float(rows[0]["epoch"])
            events = [{"t": round(float(r["epoch"]) - t0, 3), "event": r["event"]} for r in rows]
    caps = sorted(p.name for p in config.CAPTURES_DIR.glob(f"failover-{run}-*.pcap")) if config.CAPTURES_DIR.is_dir() else []
    analysis = _read(config.CAPTURES_DIR / f"failover-{run}-analysis.md")
    return {"run": run, "summary": s, "flat": _flat(run, s), "phases": phases, "probe_timeline": timeline,
            "events": events, "summary_md": _read(d / "summary.md"), "captures": caps, "capture_analysis": analysis}


def qa() -> dict:
    md = _read(config.RESULTS_DIR / "qa-checklist.md") or ""
    rows = []
    for line in md.splitlines():
        m = re.match(r"^\| (.+?) \| \*\*(PASS|FAIL)\*\* \| (.*) \|$", line)
        if m:
            rows.append({"requirement": m.group(1), "result": m.group(2), "evidence": m.group(3)})
    gen = re.search(r"Generated (\S+)", md)
    tests = _json(config.RESULTS_DIR / "test-summary.json")
    stale = _json(config.RESULTS_DIR / "stale-lock-regression.json")
    if stale:
        stale = {k: v for k, v in stale.items() if k != "checks"}
    return {"qa": {"generated": gen.group(1) if gen else None, "rows": rows,
                   "pass": sum(r["result"] == "PASS" for r in rows), "fail": sum(r["result"] == "FAIL" for r in rows)},
            "tests": tests, "stale_lock_regression": stale}


def captures() -> list[dict]:
    out = []
    if not config.CAPTURES_DIR.is_dir():
        return out
    for p in sorted(config.CAPTURES_DIR.glob("*analysis.md")):
        if p.is_symlink():
            continue
        txt = _read(p) or ""
        files = re.findall(r"^## `([^`]+)`", txt, re.M)
        totals = [int(x) for x in re.findall(r"Total packets: \*\*(\d+)\*\*", txt)]
        types: dict[str, int] = {}
        for name, cnt in re.findall(r"^\| ((?:ICMP|OSPF)[^|]*?) \| (\d+) \|$", txt, re.M):
            types[name] = types.get(name, 0) + int(cnt)
        out.append({"name": p.name, "files": files, "total_packets": sum(totals), "types": types,
                    "markdown": txt[:60_000]})
    return out


def aggregate() -> dict:
    return {"json": _json(config.FAILOVER_DIR / "aggregate.json"), "markdown": _read(config.FAILOVER_DIR / "aggregate.md")}


def to_csv(rows: list[dict]) -> str:
    if not rows:
        return ""
    keys: list[str] = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=keys, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow({k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in r.items()})
    return buf.getvalue()
