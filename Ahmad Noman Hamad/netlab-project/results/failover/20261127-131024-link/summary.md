# Failover Experiment - Measured Results

All values below are computed from timestamps recorded during the run.

| Metric | Value | Precision |
|---|---|---|
| Probes sent / lost | 2250 / 1 (0.044%) | exact count |
| Phase 'before': sent / lost / avg RTT | 398 / 0 / 0.337 ms | exact / exact / measured |
| Phase 'during': sent / lost / avg RTT | 441 / 1 / 0.276 ms | exact / exact / measured |
| Phase 'after': sent / lost / avg RTT | 1411 / 0 / 0.303 ms | exact / exact / measured |
| Outage #1 (t+8.091 s) | 1 lost probes, ~20.0 ms | +/- 20 ms (probe interval) |
| Normal next-hop (r2 -> PC2 LAN) | via 10.1.0.10 dev eth2 | observed |
| Failover next-hop (r2 -> PC2 LAN) | via 10.1.0.1 dev eth1 | observed |
| OSPF neighbour loss detected after link down | 131.5 ms | upper bound, +/- ~84 ms polling (estimate) |
| Route switched to alternate path (convergence) | 131.5 ms | upper bound, +/- ~84 ms polling (estimate) |
| OSPF adjacency FULL again after link up | 1146.9 ms | upper bound, +/- ~84 ms polling (estimate) |
| Route restored to direct path after link up | 1146.9 ms | upper bound, +/- ~84 ms polling (estimate) |
| Kernel FIB: PC2 LAN via alternate path (ip monitor) | 114.2 ms | event-driven, ~1-10 ms (docker exec stream latency) |
| Kernel FIB: PC2 LAN back on direct link (ip monitor) | 1108.4 ms | event-driven, ~1-10 ms (docker exec stream latency) |
