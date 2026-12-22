#!/usr/bin/env python3
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Sh!Va failover analysis - turns the raw measurements written by
scripts/failover.sh into summary.json, summary.md and PNG charts.

Inputs in <dir>:
  probe.csv          seq,send_epoch,status,rtt_ms  (from tools/icmp_probe.py)
  events.csv         epoch,event                   (host-side event log)
  route-monitor.csv  epoch,nexthops                (r2 route to PC2 LAN, polled)
  nbr-monitor.csv    epoch,full_count              (r2 FULL neighbours, polled)
Usage: analyze_failover.py <dir> <probe_interval_s>
(the monitor polling interval is measured from route-monitor.csv)
"""
import csv
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

d, interval = sys.argv[1], float(sys.argv[2])
probe = [r for r in csv.DictReader(open(f"{d}/probe.csv"))]
probe.sort(key=lambda r: int(r["seq"]))
events = {r["event"]: float(r["epoch"]) for r in csv.DictReader(open(f"{d}/events.csv"))}
routes = [(float(r["epoch"]), r["nexthops"]) for r in csv.DictReader(open(f"{d}/route-monitor.csv"))]
nbrs = [(float(r["epoch"]), int(r["full_count"])) for r in csv.DictReader(open(f"{d}/nbr-monitor.csv"))]

t0 = events["probe_start"]
_gaps = [b[0] - a[0] for a, b in zip(routes, routes[1:])]
poll = sum(_gaps) / len(_gaps) if _gaps else 0.0     # measured average sampling period
fail, restore = events["link_down"], events["link_up"]


def first_after(series, t, pred):
    for ts, v in series:
        if ts >= t and pred(v):
            return ts
    return None


def outages(rows):
    """Consecutive LOST runs -> list of (first_lost_send, last_lost_send, count)."""
    runs, cur = [], None
    for r in rows:
        if r["status"] == "LOST":
            t = float(r["send_epoch"])
            cur = [t, t, 1] if cur is None else [cur[0], t, cur[2] + 1]
        elif cur:
            runs.append(tuple(cur)); cur = None
    if cur:
        runs.append(tuple(cur))
    return runs


sent = len(probe)
lost = sum(r["status"] == "LOST" for r in probe)
phase = lambda a, b: [r for r in probe if a <= float(r["send_epoch"]) < b]
ph = {"before": phase(t0, fail), "during": phase(fail, restore), "after": phase(restore, 1e20)}
runs = outages(probe)
rtts = lambda rows: [float(r["rtt_ms"]) for r in rows if r["status"] == "OK"]

normal_nh = routes[0][1] if routes else ""
alt_t = first_after(routes, fail, lambda v: v and v != normal_nh)
back_t = first_after(routes, restore, lambda v: v == normal_nh)
nbr_down_t = first_after(nbrs, fail, lambda v: v < nbrs[0][1])
nbr_up_t = first_after(nbrs, restore, lambda v: v >= nbrs[0][1])
alt_nh = next((v for ts, v in routes if alt_t and ts >= alt_t), "")


# Event-driven kernel FIB log from `ip monitor route` on r2 (ms precision)
mon = []
try:
    pfx = open(f"{d}/before-r2-fib-pc2lan.txt").read().split()[0]
    for line in open(f"{d}/r2-ip-monitor-route.log"):
        t, _, txt = line.partition(",")
        if txt.startswith(pfx + " ") and not txt.startswith("Deleted"):
            mon.append((float(t), txt.strip()))
except (OSError, IndexError):
    pfx = None
_nd = normal_nh.split(" dev ")[-1] if normal_nh else None
fib_alt_t = next((t for t, x in mon if t >= fail and _nd and f"dev {_nd}" not in x), None)
fib_back_t = next((t for t, x in mon if t >= restore and _nd and f"dev {_nd}" in x), None)


def ms(a, b):
    return round((a - b) * 1000, 1) if a and b else None


summary = {
    "probe_interval_ms": interval * 1000, "poll_interval_ms_measured_avg": round(poll * 1000, 1),
    "packets_sent": sent, "packets_lost": lost,
    "loss_percent_total": round(100 * lost / sent, 3) if sent else None,
    "phases": {k: {"sent": len(v), "lost": sum(r["status"] == "LOST" for r in v),
                   "avg_rtt_ms": round(sum(rtts(v)) / len(rtts(v)), 3) if rtts(v) else None,
                   "max_rtt_ms": round(max(rtts(v)), 3) if rtts(v) else None}
               for k, v in ph.items()},
    "outage_windows": [{"start_offset_s": round(a - t0, 3), "lost_probes": c,
                        "duration_ms_estimate": round((b - a) * 1000 + interval * 1000, 1)}
                       for a, b, c in runs],
    "normal_nexthop_r2_to_pc2_lan": normal_nh,
    "failover_nexthop_r2_to_pc2_lan": alt_nh,
    "ospf_neighbor_loss_detected_ms_after_link_down": ms(nbr_down_t, fail),
    "route_switch_to_alternate_ms_after_link_down": ms(alt_t, fail),
    "ospf_adjacency_restored_ms_after_link_up": ms(nbr_up_t, restore),
    "route_restored_to_direct_ms_after_link_up": ms(back_t, restore),
    "fib_switch_to_alternate_ms_after_link_down_ipmonitor": ms(fib_alt_t, fail),
    "fib_restored_to_direct_ms_after_link_up_ipmonitor": ms(fib_back_t, restore),
    "events_offset_s": {k: round(v - t0, 3) for k, v in events.items()},
}
json.dump(summary, open(f"{d}/summary.json", "w"), indent=2)

with open(f"{d}/summary.md", "w") as f:
    f.write("# Failover Experiment - Measured Results\n\n")
    f.write("All values below are computed from timestamps recorded during the run.\n\n")
    f.write("| Metric | Value | Precision |\n|---|---|---|\n")
    f.write(f"| Probes sent / lost | {sent} / {lost} ({summary['loss_percent_total']}%) | exact count |\n")
    for k in ("before", "during", "after"):
        p = summary["phases"][k]
        f.write(f"| Phase '{k}': sent / lost / avg RTT | {p['sent']} / {p['lost']} / {p['avg_rtt_ms']} ms | exact / exact / measured |\n")
    for i, w in enumerate(summary["outage_windows"], 1):
        f.write(f"| Outage #{i} (t+{w['start_offset_s']} s) | {w['lost_probes']} lost probes, ~{w['duration_ms_estimate']} ms | +/- {interval*1000:.0f} ms (probe interval) |\n")
    if not runs:
        f.write(f"| Connectivity interruption | none observed (0 probes lost) | < {interval*1000:.0f} ms probe interval |\n")
    f.write(f"| Normal next-hop (r2 -> PC2 LAN) | {normal_nh} | observed |\n")
    f.write(f"| Failover next-hop (r2 -> PC2 LAN) | {alt_nh} | observed |\n")
    for key, label in (("ospf_neighbor_loss_detected_ms_after_link_down", "OSPF neighbour loss detected after link down"),
                       ("route_switch_to_alternate_ms_after_link_down", "Route switched to alternate path (convergence)"),
                       ("ospf_adjacency_restored_ms_after_link_up", "OSPF adjacency FULL again after link up"),
                       ("route_restored_to_direct_ms_after_link_up", "Route restored to direct path after link up")):
        v = summary[key]
        f.write(f"| {label} | {v if v is not None else 'not observed'} ms | upper bound, +/- ~{poll*1000:.0f} ms polling (estimate) |\n")

with open(f"{d}/summary.md", "a") as f:
    for key, label in (("fib_switch_to_alternate_ms_after_link_down_ipmonitor", "Kernel FIB: PC2 LAN via alternate path (ip monitor)"),
                       ("fib_restored_to_direct_ms_after_link_up_ipmonitor", "Kernel FIB: PC2 LAN back on direct link (ip monitor)")):
        v = summary[key]
        f.write(f"| {label} | {v if v is not None else 'not observed'} ms | event-driven, ~1-10 ms (docker exec stream latency) |\n")

# ---- charts -----------------------------------------------------------------
fig, ax = plt.subplots(figsize=(11, 4.2))
ok = [(float(r["send_epoch"]) - t0, float(r["rtt_ms"])) for r in probe if r["status"] == "OK"]
ls = [float(r["send_epoch"]) - t0 for r in probe if r["status"] == "LOST"]
if ok:
    ax.plot(*zip(*ok), ".", ms=3, color="#2b8cbe", label="Echo reply RTT (ms)")
if ls:
    ax.plot(ls, [0] * len(ls), "x", color="#d7301f", ms=7, label=f"Lost probe ({len(ls)})")
for k, c, lbl in (("link_down", "#d7301f", "R2-R3 link down"), ("link_up", "#1a9850", "R2-R3 link up")):
    ax.axvline(events[k] - t0, color=c, ls="--", lw=1.4, label=lbl)
if alt_t:
    ax.axvline(alt_t - t0, color="#984ea3", ls=":", lw=1.4, label="Route via R1 installed")
ax.set_xlabel("Time since experiment start (s)")
ax.set_ylabel("RTT (ms)")
_mode = "silent failure: 100% loss, link stays up" if d.rstrip("/").endswith("silent") else "link failure: interface down"
ax.set_title(f"Sh!Va lab - PC1 -> PC2 during R2-R3 {_mode} (measured)")
ax.grid(alpha=.3)
ax.legend(fontsize=8, loc="upper right")
fig.tight_layout()
fig.savefig(f"{d}/chart-rtt-timeline.png", dpi=150)

fig, ax = plt.subplots(figsize=(7, 4))
names = ["Before failure", "During failure", "After recovery"]
vals = [summary["phases"][k]["lost"] for k in ("before", "during", "after")]
sents = [summary["phases"][k]["sent"] for k in ("before", "during", "after")]
bars = ax.bar(names, vals, color=["#1a9850", "#d7301f", "#2b8cbe"])
for b, v, s in zip(bars, vals, sents):
    ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{v}/{s} lost", ha="center", va="bottom", fontsize=9)
ax.set_ylabel("Lost ICMP probes")
ax.set_title("Packet loss per experiment phase (measured)")
ax.grid(axis="y", alpha=.3)
fig.tight_layout()
fig.savefig(f"{d}/chart-loss-per-phase.png", dpi=150)
print(json.dumps(summary, indent=2))
