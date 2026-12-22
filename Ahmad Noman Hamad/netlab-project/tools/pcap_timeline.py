#!/usr/bin/env python3
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Plot ICMP and OSPF LS-Update packets per second from a PCAP (decoded with
host tcpdump), with link-down/link-up markers from a failover events.csv.
Usage: pcap_timeline.py <file.pcap> <events.csv> <out.png> <title>"""
import collections, csv, subprocess, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
pcap, evf, out, title = sys.argv[1:5]
ev = {r["event"]: float(r["epoch"]) for r in csv.DictReader(open(evf))}
t0 = ev["probe_start"]
lines = subprocess.run(["tcpdump", "-nn", "-tt", "-r", pcap], capture_output=True, text=True).stdout.splitlines()
icmp, lsu = collections.Counter(), []
for l in lines:
    t = float(l.split()[0]) - t0
    if "ICMP echo request" in l: icmp[int(t)] += 1
    if "LS-Update" in l: lsu.append(t)
fig, ax = plt.subplots(figsize=(11, 4))
xs = range(int(min(icmp, default=0)) - 2, int(max(icmp, default=0)) + 3)
ax.bar(list(xs), [icmp.get(x, 0) for x in xs], width=0.9, color="#2b8cbe", label="ICMP Echo Requests / s through R1")
for t in lsu: ax.axvline(t, color="#984ea3", lw=0.8, alpha=.7)
ax.plot([], [], color="#984ea3", label=f"OSPF LS-Update ({len(lsu)})")
ax.axvline(ev["link_down"] - t0, color="#d7301f", ls="--", lw=1.6, label="R2-R3 link down")
ax.axvline(ev["link_up"] - t0, color="#1a9850", ls="--", lw=1.6, label="R2-R3 link up")
ax.set_xlabel("Time since experiment start (s)"); ax.set_ylabel("packets per second")
ax.set_title(title); ax.grid(alpha=.3); ax.legend(fontsize=8, loc="upper right"); fig.tight_layout(); fig.savefig(out, dpi=150)
print(f"{out}: {sum(icmp.values())} echo requests, {len(lsu)} LSUs")
