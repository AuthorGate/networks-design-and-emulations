# How netlab Works - and How It Differs from Containerlab

*Sh!Va Network Automation Lab - Ahmad Noman Hamad, Network and Information Security,
An-Najah National University - Supervisor: Dr. Jehad Hamamreh*

> **Attribution.** netlab is an open-source project created by **Ivan Pepelnjak (ipSpace.net)**
> with many contributors (Jeroen van Bemmel, Stefano Sasso, Dan Partelly, Pete Crocker,
> Julien Dhaille, Jody Lemoine and others, per its `LICENSE.md`). It is released under the
> **MIT license**. Repository: <https://github.com/ipspace/netlab>. Documentation:
> <https://netlab.tools/>. This project **uses** netlab; it does not claim to have developed it.
> The PyPI package is `networklab`; the Python package it installs is `netsim`.

Everything in this document was checked against **netlab 26.10** as installed in this project
(`.venv/lib/python3.14/site-packages/netsim/`) and against the files netlab generated
from this project's `topology.yml`.

---

## 1. Purpose

netlab is a **lab orchestration and configuration generator**. You describe *what* the
network should look like (nodes, links, routing protocols) in a short YAML file. netlab then
works out *how*: addressing, interface names, per-device configuration, virtualization
provider files and the Ansible inventory. After that, it deploys and configures the lab.

| Task | Without netlab | With netlab |
|---|---|---|
| Pick IP addresses for every link | by hand | automatic IPAM from address pools |
| Map links to interface names | by hand per platform | automatic per device type |
| Write router configs (OSPF, interfaces) | by hand per vendor | Jinja2 templates per device + module |
| Write containerlab/libvirt topology | by hand | generated (`clab.yml`) |
| Build an Ansible inventory | by hand | generated (`hosts.yml`, `host_vars/`) |
| Check that the lab works | manual show commands | `netlab validate` tests in the topology |

## 2. Repository / package architecture (observed in the installed package)

| Directory in `netsim/` | Role |
|---|---|
| `cli/` | The `netlab` sub-commands: `create`, `up`, `down`, `initial`, `validate`, `connect`, `exec`, `collect`, `capture`, `graph`, `report`, `inspect`, `status`, ... |
| `augment/` | The **topology transformation pipeline**: `topology.py`, `nodes.py`, `links.py`, `addressing.py`, `groups.py`, `devices.py`, `validate.py`, `plugin.py` |
| `modules/` | Configuration modules: `ospf`, `bgp`, `isis`, `eigrp`, `ripv2`, `vlan`, `vrf`, `vxlan`, `evpn`, `mpls`, `sr`, `srv6`, `bfd`, `lag`, `stp`, `gateway`, `dhcp`, `routing`, ... |
| `devices/` | One YAML file per platform (about 40), e.g. `frr.yml`, `linux.yml`, `eos.yml`, `iosv.yml`, `srlinux.yml`, `junos.yml`, `vyos.yml`, `routeros7.yml` |
| `providers/` | Virtualization providers: `clab` (containerlab), `libvirt` (Vagrant/KVM), `external` |
| `ansible/` | Playbooks and per-device tasks used by `netlab initial` / `netlab collect` |
| `templates/` | Jinja2 configuration templates per module and device |
| `validate/` | Validation plugins, e.g. `validate/ospf/frr.py` (`ospf_neighbor`, `ospf_prefix`), `validate/linux.py` (`ping`, `route`) |
| `outputs/` | Output generators: Ansible inventory, YAML/JSON, Graphviz `graph`, D2, ... |
| `topology-defaults.yml` | Global defaults such as address pools and provider settings |

## 3. The lifecycle used in this project

![netlab workflow](../diagrams/06-netlab-workflow.png)

1. **`netlab create`** reads `topology.yml`, merges defaults (`topology-defaults.yml`,
   device and module defaults), runs the `augment` pipeline (nodes, links, IPAM, modules)
   and writes the output files:
   - `clab.yml` - the containerlab topology (container images, binds, veth links, management IPs)
   - `hosts.yml`, `ansible.cfg`, `host_vars/`, `group_vars/` - the Ansible inventory
   - `node_files/<node>/*` - rendered device configuration (FRR `initial`, `ospf`, `daemons`;
     Linux `initial`, `routing`)
   - `netlab.snapshot.pickle` - the transformed data model (read by `netlab inspect`/`report`)
2. **`netlab up`** runs `create`, checks the provider (`containerlab version`,
   `docker version`, membership of `clab_admins`, minimum containerlab version), then starts
   the lab with the provider command `containerlab deploy --reconfigure -t clab.yml`
   (from `providers/clab.yml`).
3. **`netlab initial`** deploys configuration. For FRR on containerlab, netlab binds the
   rendered scripts into the container (`/etc/config/01-initial.sh`, `/etc/config/02-ospf.sh`)
   and runs them with `docker exec`. For Linux hosts the clab provider runs the host
   scripts in the container's network namespace with `sudo ip netns exec`
   (`providers/clab/configs.py`).
4. **`netlab validate`** runs the tests from the topology's `validate:` section using
   plugins such as `ospf_neighbor()` and `ping()`.
5. **`netlab down`** destroys the lab (`containerlab destroy`).

## 4. YAML topology syntax (this project's `topology.yml`)

```yaml
name: shiva                 # lab name -> containers clab-shiva-r1 ...
provider: clab              # containerlab provider
defaults.device: frr        # default network OS
groups:
  routers: { members: [r1, r2, r3], module: [ospf], device: frr }
  hosts:   { members: [pc1, pc2], device: linux }
ospf: { area: 0.0.0.0, timers: { hello: 1, dead: 4 } }
links: [ r1-r2, r1-r3, r2-r3, pc1-r2, pc2-r3 ]
```

- `a-b` link strings create point-to-point links. A link with exactly two nodes where one
  of them is a host becomes a **stub LAN**, so the router interface is made OSPF *passive*.
- `module: [ospf]` on the `routers` group enables OSPF only where it is supported and wanted.
- Dotted keys (`defaults.devices.frr.clab.image`) are netlab shorthand for nested dictionaries.

## 5. IP addressing (IPAM)

netlab assigns addresses from named **pools**. This project overrides three of them:

| Pool | Prefix | Used for | Example generated value |
|---|---|---|---|
| `loopback` | 10.0.0.0/24, /32 per node | router-id and loopback | r1 `10.0.0.1/32` |
| `p2p` | 10.1.0.0/16, /30 per link | router-to-router links | r1 eth1 `10.1.0.1/30` <-> r2 eth1 `10.1.0.2/30` |
| `lan` | 172.16.0.0/16, /24 per LAN | host LANs | PC1 LAN `172.16.0.0/24` |

On LANs the host part is the **node id** (r2 = 2, pc1 = 4), which is why PC1 is `172.16.0.4`
and its gateway is `172.16.0.2`. The full generated table is in `results/ip-addressing.md`.

## 6. Configuration modules - OSPF

The `ospf` module (`modules/ospf.py` + templates) generated the following for R2
(`node_files/r2/ospf`, excerpt):

```
router ospf
 ospf router-id 10.0.0.2
 timers throttle spf 10 50 500
interface eth2
 ip ospf area 0.0.0.0
 ip ospf network point-to-point
 ip ospf hello-interval 1
 ip ospf dead-interval 4
interface eth3
 ip ospf passive
```

netlab chose these on its own: the router-id is the loopback; P2P links get
`network point-to-point`, which skips DR/BDR election; the host LAN is passive (no Hellos
toward PCs); SPF is throttled to 10 ms. The hello and dead timers come from this project's
`ospf.timers` setting.

## 7. Ansible integration

`netlab create` writes a full Ansible inventory (`hosts.yml`, `host_vars/r1/topology.json`,
`group_vars/frr/topology.json` with `ansible_connection: docker`, `netlab_config_mode: sh`).
netlab uses Ansible for devices that are configured over SSH/NETCONF. For FRR in containers
it uses the faster *shell-script* mode (`netlab_config_mode: sh`), but the inventory is still
generated and can be used with `ansible` / `ansible-playbook`.

## 8. Validation, graphs, configuration collection

- **Validation**: `validate:` tests in the topology. `netlab validate --list` output for this
  project is in `results/netlab-validate-list.txt`.
- **Graphs**: `netlab create -o graph:topology=...` writes Graphviz output
  (`diagrams/00-netlab-native-graph.*`).
- **Reports**: `netlab report addressing` (saved in `configurations/generated/`).
- **Collection**: `netlab collect` saves running configurations through Ansible.
  This project also saves them with `vtysh -c "show running-config"`
  (`scripts/collect-results.sh` -> `configurations/running/`).

## 9. netlab vs Containerlab

| | **Containerlab** | **netlab** |
|---|---|---|
| Layer | Lab *runtime* - starts containers and wires veth links | Lab *orchestrator / config generator* on top of a provider |
| Input | `clab.yml`: images, kinds, explicit endpoint interface names | `topology.yml`: nodes, links, modules, intent |
| IP addressing | none (you configure it yourself) | automatic IPAM |
| Device configuration | optional startup-config files you write | generated from templates per device + module |
| Routing protocols | not handled | modules: OSPF, BGP, IS-IS, ... |
| Multi-vendor abstraction | kinds per vendor | one data model rendered for ~40 platforms |
| Providers | itself | containerlab, libvirt/Vagrant, external |
| Testing | none built in | `netlab validate` |
| Relationship | **used by netlab** as the `clab` provider | generates `clab.yml` and calls `containerlab deploy` |

In short: **containerlab builds the lab; netlab decides what the lab should be and how
every device should be configured.**

## 10. Supported platforms and providers (from the installed package)

- Providers: `clab` (containerlab), `libvirt` (Vagrant + KVM), `external` (existing devices).
- Device files in `netsim/devices/` include: arcos, arubacx, asav, bird, cat8000v, cisco8000v,
  crpd, csr, cumulus, cumulus_nvue, dellos10, dnsmasq, eos, exos, fortios, frr, iol, ioll2, ios,
  iosv, iosvl2, iosxr, junos, linux, netscaler, nxos, openbsd, routeros, routeros7, sonic,
  srlinux, sros, srsim, vjunos-router, vjunos-switch, vmx, vpp, vptx, vsrx, vyos.

## 11. Version compatibility found in this project

| netlab release | Minimum containerlab (`providers/clab.yml` -> `version`) |
|---|---|
| 26.11 | 0.83.0 |
| 26.07 - 26.10 | 0.75.0 |

The VM has containerlab **0.79.0**, so the project pins **netlab 26.10**
(`requirements.txt`). Newer netlab would need `sudo containerlab version upgrade`.

## References

1. netlab source repository - <https://github.com/ipspace/netlab> (MIT license)
2. netlab documentation - <https://netlab.tools/>
3. netlab on PyPI (`networklab`) - <https://pypi.org/project/networklab/>
4. Containerlab documentation - <https://containerlab.dev/>
5. FRRouting documentation - <https://docs.frrouting.org/>
6. Installed netlab 26.10 sources: `netsim/providers/clab.yml`, `netsim/providers/clab/configs.py`,
   `netsim/devices/frr.yml`, `netsim/devices/linux.yml`, `netsim/validate/ospf/frr.py`
