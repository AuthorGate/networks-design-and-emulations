# Failover Experiment - Measured Results

All values below are computed from timestamps recorded during the run.

| Metric | Value | Precision |
|---|---|---|
| Probes sent / lost | 2500 / 1 (0.04%) | exact count |
| Phase 'before': sent / lost / avg RTT | 397 / 0 / 0.26 ms | exact / exact / measured |
| Phase 'during': sent / lost / avg RTT | 682 / 1 / 0.282 ms | exact / exact / measured |
| Phase 'after': sent / lost / avg RTT | 1421 / 0 / 0.272 ms | exact / exact / measured |
| Outage #1 (t+8.066 s) | 1 lost probes, ~20.0 ms | +/- 20 ms (probe interval) |
| Normal next-hop (r2 -> PC2 LAN) | via 10.1.0.10 dev eth2 | observed |
| Failover next-hop (r2 -> PC2 LAN) | via 10.1.0.1 dev eth1 | observed |
| OSPF neighbour loss detected after link down | 70.9 ms | upper bound, +/- ~67 ms polling (estimate) |
| Route switched to alternate path (convergence) | 146.0 ms | upper bound, +/- ~67 ms polling (estimate) |
| OSPF adjacency FULL again after link up | 1074.7 ms | upper bound, +/- ~67 ms polling (estimate) |
| Route restored to direct path after link up | 1143.5 ms | upper bound, +/- ~67 ms polling (estimate) |
| Kernel FIB: PC2 LAN via alternate path (ip monitor) | 78.1 ms | event-driven, ~1-10 ms (docker exec stream latency) |
| Kernel FIB: PC2 LAN back on direct link (ip monitor) | 1081.5 ms | event-driven, ~1-10 ms (docker exec stream latency) |
