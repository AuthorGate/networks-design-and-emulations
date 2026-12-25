# Failover Experiment - Measured Results

All values below are computed from timestamps recorded during the run.

| Metric | Value | Precision |
|---|---|---|
| Probes sent / lost | 2450 / 2 (0.082%) | exact count |
| Phase 'before': sent / lost / avg RTT | 394 / 0 / 0.263 ms | exact / exact / measured |
| Phase 'during': sent / lost / avg RTT | 649 / 2 / 0.308 ms | exact / exact / measured |
| Phase 'after': sent / lost / avg RTT | 1407 / 0 / 0.294 ms | exact / exact / measured |
| Outage #1 (t+8.062 s) | 2 lost probes, ~38.2 ms | +/- 20 ms (probe interval) |
| Normal next-hop (r2 -> PC2 LAN) | via 10.1.0.10 dev eth2 | observed |
| Failover next-hop (r2 -> PC2 LAN) | via 10.1.0.1 dev eth1 | observed |
| OSPF neighbour loss detected after link down | 133.1 ms | upper bound, +/- ~82 ms polling (estimate) |
| Route switched to alternate path (convergence) | 133.1 ms | upper bound, +/- ~82 ms polling (estimate) |
| OSPF adjacency FULL again after link up | 1158.1 ms | upper bound, +/- ~82 ms polling (estimate) |
| Route restored to direct path after link up | 1158.1 ms | upper bound, +/- ~82 ms polling (estimate) |
| Kernel FIB: PC2 LAN via alternate path (ip monitor) | 110.8 ms | event-driven, ~1-10 ms (docker exec stream latency) |
| Kernel FIB: PC2 LAN back on direct link (ip monitor) | 1139.3 ms | event-driven, ~1-10 ms (docker exec stream latency) |
