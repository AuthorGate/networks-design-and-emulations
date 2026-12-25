#!/usr/bin/env python3
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Sh!Va PCAP summary - decodes capture files with the host's tcpdump
(reading a file needs no privileges) and reports ONLY what was observed.

Usage: pcap_summary.py file.pcap [...]  > analysis.md
"""
import collections
import re
import subprocess
import sys

OSPF_TYPES = ["Hello", "Database Description", "LS-Request", "LS-Update", "LS-Ack"]


def decode(path):
    out = subprocess.run(["tcpdump", "-nn", "-tt", "-v", "-r", path],
                         capture_output=True, text=True).stdout
    # join continuation lines (start with whitespace) to their packet line
    pkts, cur = [], ""
    for line in out.splitlines():
        if line[:1].isdigit():
            if cur:
                pkts.append(cur)
            cur = line
        else:
            cur += " " + line.strip()
    if cur:
        pkts.append(cur)
    return pkts


print("# Packet Capture Analysis (observed data only)\n")
print("Decoded with `tcpdump -nn -tt -v -r <file>` on the Ubuntu host.\n")
for path in sys.argv[1:]:
    pkts = decode(path)
    c = collections.Counter()
    dsts, srcs, ttl = collections.Counter(), collections.Counter(), set()
    first = {}
    for p in pkts:
        if "proto OSPF (89)" in p:
            m = re.search(r"OSPFv2, (Hello|Database Description|LS-Request|LS-Update|LS-Ack)", p)
            kind = "OSPF " + (m.group(1) if m else "other")
            d = re.search(r"\) ([\d.]+) > ([\d.]+):", p)
            if d:
                srcs[d.group(1)] += 1
                dsts[d.group(2)] += 1
            t = re.search(r"\bttl (\d+)", p)
            if t:
                ttl.add(t.group(1))
        elif "ICMP echo request" in p:
            kind = "ICMP Echo Request"
        elif "ICMP echo reply" in p:
            kind = "ICMP Echo Reply"
        elif "ICMP" in p:
            kind = "ICMP other"
        else:
            kind = "other"
        c[kind] += 1
        first.setdefault(kind, p)
    print(f"## `{path.split('/')[-1]}`\n")
    print(f"Total packets: **{len(pkts)}**\n")
    print("| Packet type | Count |\n|---|---|")
    for k, v in sorted(c.items()):
        print(f"| {k} | {v} |")
    if srcs:
        print(f"\nOSPF sources: {', '.join(sorted(srcs))}  ")
        print(f"OSPF destinations: {', '.join(f'{k} ({v})' for k, v in dsts.most_common())}  ")
        print(f"OSPF IP TTL values seen: {', '.join(sorted(ttl))}")
    print("\nFirst example of each observed type:\n")
    print("```")
    for k in sorted(first):
        print(f"[{k}] {first[k][:400]}")
    print("```\n")
    if pkts:
        ts = [float(p.split()[0]) for p in pkts]
        hel = [float(p.split()[0]) for p in pkts if "OSPFv2, Hello" in p]
        print(f"Capture span: {ts[-1]-ts[0]:.2f} s")
        if len(hel) > 2:
            # per-source hello spacing
            per = collections.defaultdict(list)
            for p in pkts:
                if "OSPFv2, Hello" in p:
                    s = re.search(r"\) ([\d.]+) >", p)
                    per[s.group(1) if s else "?"].append(float(p.split()[0]))
            for s, l in per.items():
                if len(l) > 2:
                    gaps = [b - a for a, b in zip(l, l[1:])]
                    print(f"  - Hello interval from {s}: avg {sum(gaps)/len(gaps):.3f} s over {len(gaps)} gaps")
        print()
