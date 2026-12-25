# Failover Experiment - Measured Results

All values below are computed from timestamps recorded during the run.

| Metric | Value | Precision |
|---|---|---|
| Probes sent / lost | 2500 / 1 (0.04%) | exact count |
| Phase 'before': sent / lost / avg RTT | 397 / 0 / 0.162 ms | exact / exact / measured |
| Phase 'during': sent / lost / avg RTT | 676 / 1 / 0.163 ms | exact / exact / measured |
| Phase 'after': sent / lost / avg RTT | 1427 / 0 / 0.15 ms | exact / exact / measured |
| Outage #1 (t+8.063 s) | 1 lost probes, ~20.0 ms | +/- 20 ms (probe interval) |
| Normal next-hop (r2 -> PC2 LAN) | via 10.1.0.10 dev eth2 | observed |
| Failover next-hop (r2 -> PC2 LAN) | via 10.1.0.1 dev eth1 | observed |
| OSPF neighbour loss detected after link down | 53.5 ms | upper bound, +/- ~45 ms polling (estimate) |
| Route switched to alternate path (convergence) | 113.9 ms | upper bound, +/- ~45 ms polling (estimate) |
| OSPF adjacency FULL again after link up | 1047.2 ms | upper bound, +/- ~45 ms polling (estimate) |
| Route restored to direct path after link up | 1093.9 ms | upper bound, +/- ~45 ms polling (estimate) |
| Kernel FIB: PC2 LAN via alternate path (ip monitor) | 74.3 ms | event-driven, ~1-10 ms (docker exec stream latency) |
| Kernel FIB: PC2 LAN back on direct link (ip monitor) | 1069.4 ms | event-driven, ~1-10 ms (docker exec stream latency) |
