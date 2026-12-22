#!/usr/bin/env python3
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Sh!Va diagram generator - writes Graphviz .dot files built from netlab's
data model (results/netlab-nodes.json) and, for path diagrams, from measured
traceroute outputs when they exist. Rendering is done by generate-diagrams.sh.

Usage: gen_diagrams.py <nodes.json> <results-dir> <out-dir>
"""
import glob
import ipaddress
import json
import os
import re
import sys

nodes = json.load(open(sys.argv[1]))
res, out = sys.argv[2], sys.argv[3]
os.makedirs(out, exist_ok=True)

BG, FG, R_C, H_C, EDGE, ACC, BAD = "#0d1117", "#e6edf3", "#1f6feb", "#238636", "#8b949e", "#f0b429", "#f85149"
GRAPH = (f'bgcolor="{BG}" fontcolor="{FG}" fontname="DejaVu Sans" pad=0.4 labelloc=t fontsize=20 ')
NODE = f'node [fontname="DejaVu Sans" fontcolor="{FG}" style="filled,rounded" shape=box penwidth=2];'
EDGEA = f'edge [fontname="DejaVu Sans" fontcolor="{FG}" color="{EDGE}" penwidth=2 fontsize=10 dir=none];'
routers = sorted(n for n in nodes if nodes[n]["device"] != "linux")
hosts = sorted(n for n in nodes if nodes[n]["device"] == "linux")


def links():
    seen = set()
    for n in sorted(nodes):
        for i in nodes[n].get("interfaces", []):
            for nb in i.get("neighbors", []):
                key = tuple(sorted([(n, i["ifname"]), (nb["node"], nb["ifname"])]))
                if key in seen:
                    continue
                seen.add(key)
                yield n, i, nb


def node_decl(detail=False):
    s = []
    for r in routers:
        lb = nodes[r].get("loopback", {}).get("ipv4", "")
        lab = f"{r.upper()}\\nFRRouting" + (f"\\nlo {lb}\\nrouter-id {nodes[r]['ospf']['router_id']}" if detail else "")
        s.append(f'{r} [label="{lab}" fillcolor="{R_C}" color="#58a6ff" shape=box3d];')
    for h in hosts:
        lab = f"{h.upper()}\\nLinux host" + (f"\\ngw {nodes[h]['interfaces'][0].get('gateway',{}).get('ipv4','').split('/')[0]}" if detail else "")
        s.append(f'{h} [label="{lab}" fillcolor="{H_C}" color="#3fb950"];')
    return "\n".join(s)


def write(name, body, title, extra=""):
    with open(f"{out}/{name}.dot", "w") as f:
        f.write(f'graph "{name}" {{\n{GRAPH} label="{title}"\n{extra}\n{NODE}\n{EDGEA}\n{body}\n}}\n')


# 1. overview ------------------------------------------------------------------
body = node_decl() + "\n{rank=min; r1}\n{rank=same; r2; r3}\n{rank=max; pc1; pc2}\n"
for a, i, nb in links():
    body += f'{a} -- {nb["node"]};\n'
write("01-topology-overview", body, "Sh!Va Lab - Physical Topology (from netlab topology.yml)")

# 2. detailed with interface names -------------------------------------------
body = node_decl(True) + "\n{rank=min; r1}\n{rank=same; r2; r3}\n{rank=max; pc1; pc2}\n"
for a, i, nb in links():
    body += f'{a} -- {nb["node"]} [taillabel="{i["ifname"]}" headlabel="{nb["ifname"]}" labeldistance=2.2];\n'
body += (f'mgmt [label="netlab_mgmt bridge\\n192.168.121.0/24\\n(eth0 on every node - management only)" '
         f'shape=note fillcolor="#30363d" color="{EDGE}" fontsize=10];\n')
write("02-topology-interfaces", body, "Detailed Topology - actual interface names (netlab generated)")

# 3. IP addressing ------------------------------------------------------------
body = node_decl(True) + "\n{rank=min; r1}\n{rank=same; r2; r3}\n{rank=max; pc1; pc2}\n"
for a, i, nb in links():
    net = ipaddress.ip_interface(i["ipv4"]).network
    body += (f'{a} -- {nb["node"]} [label="{net}" taillabel="{i["ifname"]}\\n.{i["ipv4"].split("/")[0].split(".")[-1]}" '
             f'headlabel="{nb["ifname"]}\\n.{nb["ipv4"].split("/")[0].split(".")[-1]}" labeldistance=3.2 labelangle=35 fontcolor="{ACC}"];\n')
write("03-ip-addressing", body, "IP Addressing Plan (allocated automatically by netlab)", "nodesep=2.2 ranksep=1.6")


# 4/5. routing paths from measured traceroutes ---------------------------------
ip2node = {}
for n in nodes:
    for i in nodes[n].get("interfaces", []):
        if i.get("ipv4"):
            ip2node[i["ipv4"].split("/")[0]] = n
    if nodes[n].get("loopback", {}).get("ipv4"):
        ip2node[nodes[n]["loopback"]["ipv4"].split("/")[0]] = n


def trace_path(path):
    hops = ["pc1"]
    for line in open(path).read().splitlines()[1:]:
        m = re.match(r"\s*\d+\s+([\d.]+)", line)
        if m and ip2node.get(m.group(1)) and ip2node[m.group(1)] != hops[-1]:
            hops.append(ip2node[m.group(1)])
    return hops


def latest(pattern):
    f = sorted(glob.glob(pattern))
    return f[-1] if f else None


def path_diagram(name, title, trace, failed_link, fallback, note):
    hops = trace_path(trace) if trace else fallback
    src = f"measured: {os.path.relpath(trace, os.path.dirname(res))}" if trace else "EXPECTED path (no measurement yet)"
    pairs = {tuple(sorted(p)) for p in zip(hops, hops[1:])}
    body = node_decl() + "\n{rank=min; r1}\n{rank=same; r2; r3}\n{rank=max; pc1; pc2}\n"
    for a, i, nb in links():
        k = tuple(sorted((a, nb["node"])))
        if failed_link and k == tuple(sorted(failed_link)):
            body += f'{a} -- {nb["node"]} [color="{BAD}" style=dashed label="  LINK DOWN  " fontcolor="{BAD}"];\n'
        elif k in pairs:
            body += f'{a} -- {nb["node"]} [color="{ACC}" penwidth=5];\n'
        else:
            body += f'{a} -- {nb["node"]};\n'
    body += (f'legend [shape=note fillcolor="#161b22" color="{EDGE}" fontsize=10 '
             f'label="PC1 -> PC2 path: {" > ".join(h.upper() for h in hops)}\\n{note}\\nSource: {src}"];\n')
    write(name, body, title)


path_diagram("04-routing-normal", "Normal Routing Path PC1 -> PC2",
             latest(f"{res}/tests/*/traceroute-pc1-pc2.txt"), None,
             ["pc1", "r2", "r3", "pc2"], "OSPF lowest cost: direct R2-R3 link")
path_diagram("05-routing-failover", "Failover Routing Path (R2-R3 link down)",
             latest(f"{res}/failover/*-link/during-traceroute-pc1-pc2.txt"), ("r2", "r3"),
             ["pc1", "r2", "r1", "r3", "pc2"], "OSPF reconverged through R1")

# 6. netlab workflow -------------------------------------------------------------
wf = f'''rankdir=LR; node [fontname="DejaVu Sans" fontcolor="{FG}" style="filled,rounded" shape=box penwidth=2 fillcolor="#161b22" color="#58a6ff"];
edge [color="{ACC}" penwidth=2 fontcolor="{FG}" fontname="DejaVu Sans" fontsize=10];
topo [label="topology.yml\\n(nodes, links, modules:\\nospf, validate tests)" fillcolor="#1f6feb"];
create [label="netlab create\\ntransform + validate\\ndata model"];
addr [label="IPAM: loopbacks,\\nP2P /30, LAN /24"];
files [label="clab.yml\\nhosts.yml / ansible.cfg\\nhost_vars / group_vars\\nnode_files/*" shape=folder];
deploy [label="netlab up\\n-> containerlab deploy"];
init [label="netlab initial\\nFRR config: docker exec\\nhost config scripts"];
val [label="netlab validate\\n+ scripts/test.sh" fillcolor="#238636"];
topo -> create -> addr -> files -> deploy -> init -> val;
'''
with open(f"{out}/06-netlab-workflow.dot", "w") as f:
    f.write(f'digraph wf {{ {GRAPH} label="netlab Automation Workflow"\n{wf}}}\n')

# 7. containerlab architecture ---------------------------------------------------
arch = f'''compound=true; node [fontname="DejaVu Sans" fontcolor="{FG}" style="filled,rounded" shape=box penwidth=2 fillcolor="#161b22" color="#58a6ff"];
edge [color="{EDGE}" penwidth=2 fontcolor="{FG}" fontname="DejaVu Sans" fontsize=10 dir=none];
subgraph cluster_host {{ label="Ubuntu 26.04 VM (VMware) - Linux kernel network namespaces" color="#30363d" fontcolor="{FG}" style=rounded;
  docker [label="Docker Engine" fillcolor="#1f6feb"];
  clab [label="containerlab (setuid, clab_admins)"];
  mgmt [label="netlab_mgmt bridge\\n192.168.121.0/24" shape=cylinder fillcolor="#30363d"];
  subgraph cluster_c {{ label="Lab containers (one netns each)" color="#30363d" fontcolor="{FG}";
'''
for n in routers + hosts:
    img = nodes[n].get("box", "")
    arch += f'    c_{n} [label="clab-shiva-{n}\\n{img}" fillcolor="{R_C if n in routers else H_C}"];\n'
arch += "  }\n}\n"
for a, i, nb in links():
    arch += f'c_{a} -- c_{nb["node"]} [label="veth {i["ifname"]}<->{nb["ifname"]}" color="{ACC}"];\n'
for n in routers + hosts:
    arch += f'c_{n} -- mgmt [style=dotted label="eth0"];\n'
arch += 'clab -- docker [dir=forward label="creates containers"]; ssh [label="Windows 11\\nSSH client" fillcolor="#30363d"]; ssh -- clab [style=dashed label="SSH (ens33)"];\n'
with open(f"{out}/07-containerlab-architecture.dot", "w") as f:
    f.write(f'graph arch {{ {GRAPH} label="Containerlab Architecture" \n{arch}}}\n')

# 8. OSPF convergence workflow ---------------------------------------------------
conv = f'''rankdir=TB; node [fontname="DejaVu Sans" fontcolor="{FG}" style="filled,rounded" shape=box penwidth=2 fillcolor="#161b22" color="#58a6ff"];
edge [color="{ACC}" penwidth=2 fontcolor="{FG}" fontname="DejaVu Sans" fontsize=10];
f [label="R2-R3 link fails" fillcolor="#da3633"];
d1 [label="Carrier loss (ip link down)\\ninterface-down event: immediate"];
d2 [label="Silent loss (tc netem 100%)\\nno Hellos for dead-interval = 4 s"];
nd [label="Neighbour R2<->R3 removed\\n(Full -> Down)"];
lsa [label="R2 and R3 originate new Router-LSAs\\nflooded via R1 (LS-Update / LS-Ack)"];
spf [label="SPF recalculation\\n(throttle spf 10 ms initial)"];
rib [label="RIB/FIB update: PC2 LAN via R1\\n(R2 -> R1 -> R3)"];
ok [label="Traffic restored on alternate path" fillcolor="#238636"];
rec [label="Link restored: Hello -> 2-Way -> ExStart\\n-> Exchange -> Loading -> Full\\nSPF picks direct path again" fillcolor="#1f6feb"];
f -> d1; f -> d2; d1 -> nd; d2 -> nd; nd -> lsa -> spf -> rib -> ok -> rec;
'''
with open(f"{out}/08-ospf-convergence-workflow.dot", "w") as f:
    f.write(f'digraph conv {{ {GRAPH} label="OSPF Failure Detection and Convergence"\n{conv}}}\n')
print("dot files written to", out)
