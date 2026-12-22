# Failover Experiment - Measured Results

All values below are computed from timestamps recorded during the run.

| Metric | Value | Precision |
|---|---|---|
| Probes sent / lost | 2500 / 2 (0.08%) | exact count |
| Phase 'before': sent / lost / avg RTT | 397 / 0 / 0.197 ms | exact / exact / measured |
| Phase 'during': sent / lost / avg RTT | 682 / 2 / 0.267 ms | exact / exact / measured |
| Phase 'after': sent / lost / avg RTT | 1421 / 0 / 0.198 ms | exact / exact / measured |
| Outage #1 (t+8.063 s) | 2 lost probes, ~37.1 ms | +/- 20 ms (probe interval) |
| Normal next-hop (r2 -> PC2 LAN) | via 10.1.0.10 dev eth2 | observed |
| Failover next-hop (r2 -> PC2 LAN) | via 10.1.0.1 dev eth1 | observed |
| OSPF neighbour loss detected after link down | 70.7 ms | upper bound, +/- ~56 ms polling (estimate) |
| Route switched to alternate path (convergence) | 152.4 ms | upper bound, +/- ~56 ms polling (estimate) |
| OSPF adjacency FULL again after link up | 1087.4 ms | upper bound, +/- ~56 ms polling (estimate) |
| Route restored to direct path after link up | 1158.7 ms | upper bound, +/- ~56 ms polling (estimate) |
| Kernel FIB: PC2 LAN via alternate path (ip monitor) | 72.4 ms | event-driven, ~1-10 ms (docker exec stream latency) |
| Kernel FIB: PC2 LAN back on direct link (ip monitor) | 1084.3 ms | event-driven, ~1-10 ms (docker exec stream latency) |
