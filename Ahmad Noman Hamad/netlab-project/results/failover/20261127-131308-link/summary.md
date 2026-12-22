# Failover Experiment - Measured Results

All values below are computed from timestamps recorded during the run.

| Metric | Value | Precision |
|---|---|---|
| Probes sent / lost | 2250 / 1 (0.044%) | exact count |
| Phase 'before': sent / lost / avg RTT | 396 / 0 / 0.291 ms | exact / exact / measured |
| Phase 'during': sent / lost / avg RTT | 440 / 1 / 0.288 ms | exact / exact / measured |
| Phase 'after': sent / lost / avg RTT | 1414 / 0 / 0.299 ms | exact / exact / measured |
| Outage #1 (t+8.083 s) | 1 lost probes, ~20.0 ms | +/- 20 ms (probe interval) |
| Normal next-hop (r2 -> PC2 LAN) | via 10.1.0.10 dev eth2 | observed |
| Failover next-hop (r2 -> PC2 LAN) | via 10.1.0.1 dev eth1 | observed |
| OSPF neighbour loss detected after link down | 139.4 ms | upper bound, +/- ~87 ms polling (estimate) |
| Route switched to alternate path (convergence) | 139.4 ms | upper bound, +/- ~87 ms polling (estimate) |
| OSPF adjacency FULL again after link up | 1192.7 ms | upper bound, +/- ~87 ms polling (estimate) |
| Route restored to direct path after link up | 1192.7 ms | upper bound, +/- ~87 ms polling (estimate) |
| Kernel FIB: PC2 LAN via alternate path (ip monitor) | 113.1 ms | event-driven, ~1-10 ms (docker exec stream latency) |
| Kernel FIB: PC2 LAN back on direct link (ip monitor) | 1110.5 ms | event-driven, ~1-10 ms (docker exec stream latency) |
