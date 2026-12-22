# Network Validation Results

Run: `20261128-111607` (raw outputs: `results/tests/20261128-111607/`)

**Total 18 | PASS 18 | FAIL 0 | BLOCKED 0**

| ID | Test | Status | Detail | Evidence |
|---|---|---|---|---|
| T01 | All 5 lab containers running | **PASS** | 5/5 running | `results/tests/20261128-111607/containers.txt` |
| T02 | IPv4 addresses match netlab plan | **PASS** | 10/10 interfaces | `results/tests/20261128-111607/ip-addr-r1.txt` |
| T03 | Data-plane interfaces operationally UP | **PASS** | 10/10 UP | `` |
| T04 | OSPF process running with netlab router-ids | **PASS** | r1/r2/r3 router-id = loopback | `results/tests/20261128-111607/ospf-r1.txt` |
| T05 | All OSPF adjacencies FULL | **PASS** | r1-r2:Full/- r1-r3:Full/- r2-r1:Full/- r2-r3:Full/- r3-r1:Full/- r3-r2:Full/-  | `results/tests/20261128-111607/ospf-neighbors-r1.txt` |
| T06 | Remote LANs + loopbacks learned dynamically (OSPF) | **PASS** | all expected O routes present | `results/tests/20261128-111607/routes-r1.txt` |
| T07 | r1 -> r2 directly connected (10.1.0.2) | **PASS** | 0% packet loss | `results/tests/20261128-111607/ping-r1-r2.txt` |
| T08 | r1 -> r3 directly connected (10.1.0.6) | **PASS** | 0% packet loss | `results/tests/20261128-111607/ping-r1-r3.txt` |
| T09 | r2 -> r3 directly connected (10.1.0.10) | **PASS** | 0% packet loss | `results/tests/20261128-111607/ping-r2-r3.txt` |
| T10 | r1 loopback -> r2/r3 loopbacks (OSPF routes) | **PASS** | 0% loss | `results/tests/20261128-111607/ping-r1-loopbacks.txt` |
| T11 | PC1 -> PC2 ping (172.16.1.5) | **PASS** | 0% packet loss | `results/tests/20261128-111607/ping-pc1-pc2.txt` |
| T12 | PC2 -> PC1 ping (172.16.0.4) | **PASS** | 0% packet loss | `results/tests/20261128-111607/ping-pc2-pc1.txt` |
| T13 | Hosts reach remote subnet gateways | **PASS** | pc1->172.16.1.3, pc2->172.16.0.2 | `results/tests/20261128-111607/ping-remote-gateways.txt` |
| T14 | Host routing uses data-plane eth1 (not mgmt eth0) | **PASS** | pc1 via 172.16.0.2, pc2 via 172.16.1.3 | `results/tests/20261128-111607/route-get.txt` |
| T15 | Traceroute PC1->PC2 = pc1>r2>r3>pc2 (direct R2-R3 link) | **PASS** | hops: 172.16.0.2 10.1.0.10 172.16.1.5  | `results/tests/20261128-111607/traceroute-pc1-pc2.txt` |
| T16 | Reverse traceroute PC2->PC1 | **PASS** | hops: 172.16.1.3 10.1.0.9 172.16.0.4  | `results/tests/20261128-111607/traceroute-pc2-pc1.txt` |
| T17 | 50 pings crossed r2 eth2 -> r3 eth2 (interface counters) | **PASS** | +51 tx / +51 rx; mgmt +0 | `results/tests/20261128-111607/interface-counters.txt` |
| T18 | netlab validate (topology.yml validate: section) | **PASS** | [SUCCESS] Tests passed: 5 | `results/tests/20261128-111607/netlab-validate.txt` |
