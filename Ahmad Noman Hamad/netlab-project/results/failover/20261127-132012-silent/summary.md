# Failover Experiment - Measured Results

All values below are computed from timestamps recorded during the run.

| Metric | Value | Precision |
|---|---|---|
| Probes sent / lost | 2500 / 164 (6.56%) | exact count |
| Phase 'before': sent / lost / avg RTT | 396 / 0 / 0.31 ms | exact / exact / measured |
| Phase 'during': sent / lost / avg RTT | 866 / 164 / 0.339 ms | exact / exact / measured |
| Phase 'after': sent / lost / avg RTT | 1238 / 0 / 0.315 ms | exact / exact / measured |
| Outage #1 (t+8.106 s) | 164 lost probes, ~3280.1 ms | +/- 20 ms (probe interval) |
| Normal next-hop (r2 -> PC2 LAN) | via 10.1.0.10 dev eth2 | observed |
| Failover next-hop (r2 -> PC2 LAN) | via 10.1.0.1 dev eth1 | observed |
| OSPF neighbour loss detected after link down | 3371.4 ms | upper bound, +/- ~89 ms polling (estimate) |
| Route switched to alternate path (convergence) | 3441.3 ms | upper bound, +/- ~89 ms polling (estimate) |
| OSPF adjacency FULL again after link up | 1115.3 ms | upper bound, +/- ~89 ms polling (estimate) |
| Route restored to direct path after link up | 1115.3 ms | upper bound, +/- ~89 ms polling (estimate) |
| Kernel FIB: PC2 LAN via alternate path (ip monitor) | 3376.9 ms | event-driven, ~1-10 ms (docker exec stream latency) |
| Kernel FIB: PC2 LAN back on direct link (ip monitor) | 1084.0 ms | event-driven, ~1-10 ms (docker exec stream latency) |
