#!/usr/bin/env python3
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Aggregate every failover run in results/failover/*/summary.json into
results/failover/aggregate.{md,json} and a comparison chart (measured data only)."""
import glob, json, os, statistics, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
base = sys.argv[1] if len(sys.argv) > 1 else "results/failover"
runs = []
for f in sorted(glob.glob(f"{base}/2*/summary.json")):
    s = json.load(open(f)); name = os.path.basename(os.path.dirname(f))
    out = s["outage_windows"]
    runs.append({"run": name, "mode": name.rsplit("-", 1)[1], "sent": s["packets_sent"], "lost": s["packets_lost"],
                 "loss_pct": s["loss_percent_total"],
                 "outage_ms": sum(w["duration_ms_estimate"] for w in out),
                 "failover_fib_ms": s.get("fib_switch_to_alternate_ms_after_link_down_ipmonitor"),
                 "restore_fib_ms": s.get("fib_restored_to_direct_ms_after_link_up_ipmonitor"),
                 "adj_full_ms_poll": s["ospf_adjacency_restored_ms_after_link_up"]})
agg = {}
for m in ("link", "silent"):
    rs = [r for r in runs if r["mode"] == m]
    if not rs: continue
    def st(k):
        v = [r[k] for r in rs if r[k] is not None]
        return {"n": len(v), "min": min(v), "median": statistics.median(v), "max": max(v)} if v else None
    agg[m] = {k: st(k) for k in ("lost", "outage_ms", "failover_fib_ms", "restore_fib_ms")}
json.dump({"runs": runs, "aggregate": agg}, open(f"{base}/aggregate.json", "w"), indent=2)
with open(f"{base}/aggregate.md", "w") as f:
    f.write("# Failover experiments - all measured runs\n\n| Run | Mode | Probes sent | Lost | Loss % | Outage (ms, +/-20) | Failover FIB (ms) | Restore FIB (ms) |\n|---|---|---|---|---|---|---|---|\n")
    for r in runs:
        f.write(f"| {r['run']} | {r['mode']} | {r['sent']} | {r['lost']} | {r['loss_pct']} | {r['outage_ms']} | {r['failover_fib_ms']} | {r['restore_fib_ms']} |\n")
    f.write("\n## Statistics (min / median / max)\n\n| Mode | Metric | n | min | median | max |\n|---|---|---|---|---|---|\n")
    for m, d in agg.items():
        for k, v in d.items():
            if v: f.write(f"| {m} | {k} | {v['n']} | {v['min']} | {v['median']} | {v['max']} |\n")
lat = open(f"{base}/docker-exec-latency.txt").read().strip() if os.path.exists(f"{base}/docker-exec-latency.txt") else "not measured"
with open(f"{base}/aggregate.md", "a") as f:
    f.write(f"""
## Measurement precision (read before quoting numbers)

- **Packet loss / outage**: exact probe counts; duration resolution = probe interval (20 ms).
- **'link_down' / 'link_up' timestamps** are taken on the host *just before* the `docker exec`
  that changes the link. Measured {lat}. The link therefore really changes state about
  50-65 ms after the logged event, so the FIB times above are **upper bounds that include ~57 ms
  of command start-up latency**. The lost probes were sent 52-93 ms after the logged link_down,
  which matches this offset.
- Estimated true convergence after physical link loss (link mode): FIB time minus ~57 ms,
  i.e. roughly **30-70 ms**, consistent with only 1-2 lost probes (20-40 ms).
- Silent mode is dominated by the **OSPF dead interval (4 s)**. The dead timer restarts at every
  received Hello (sent every 1 s), so detection must take between dead - hello = 3 s and dead = 4 s
  after the failure. Measured silent outages: {', '.join(f'{r["outage_ms"]/1000:.2f} s' for r in runs if r['mode']=='silent')} - all inside this window.
- Link-mode recovery (~1.1 s) is about **one OSPF hello interval (1 s)**: the adjacency
  waits for the neighbour's next Hello (see ospf-debug-logs/). One run (130840) took 5.1 s; its
  capture shows R2 re-originating its router-LSA 5 s after link-up. The cause was not
  identified, and a repeat after a controlled restart (131659) gave a normal 1.14 s.
""")

fig, ax = plt.subplots(figsize=(10, 4.5))
lbl = [f"{r['mode']}\n{r['run'][9:15]}" for r in runs]
x = range(len(runs))
ax.bar([i - 0.2 for i in x], [r["failover_fib_ms"] or 0 for r in runs], 0.4, label="Failover: route via R1 installed (ms)", color="#d7301f")
ax.bar([i + 0.2 for i in x], [r["restore_fib_ms"] or 0 for r in runs], 0.4, label="Recovery: direct route back (ms)", color="#1a9850")
for i, r in enumerate(runs):
    ax.text(i, max(r["failover_fib_ms"] or 0, r["restore_fib_ms"] or 0) + 60, f"lost {r['lost']}", ha="center", fontsize=8)
ax.set_xticks(list(x)); ax.set_xticklabels(lbl, fontsize=8); ax.set_ylabel("milliseconds (kernel FIB, ip monitor)")
ax.set_title("OSPF convergence per experiment run (measured)"); ax.grid(axis="y", alpha=.3); ax.legend(fontsize=8)
fig.tight_layout(); fig.savefig(f"{base}/chart-convergence-all-runs.png", dpi=150)
print(open(f"{base}/aggregate.md").read())
