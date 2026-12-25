# Failover Experiment - Measured Results

All values below are computed from timestamps recorded during the run.

| Metric | Value | Precision |
|---|---|---|
| Probes sent / lost | 2500 / 195 (7.8%) | exact count |
| Phase 'before': sent / lost / avg RTT | 396 / 0 / 0.248 ms | exact / exact / measured |
| Phase 'during': sent / lost / avg RTT | 888 / 195 / 0.239 ms | exact / exact / measured |
| Phase 'after': sent / lost / avg RTT | 1216 / 0 / 0.245 ms | exact / exact / measured |
| Outage #1 (t+8.095 s) | 195 lost probes, ~3899.5 ms | +/- 20 ms (probe interval) |
| Normal next-hop (r2 -> PC2 LAN) | via 10.1.0.10 dev eth2 | observed |
| Failover next-hop (r2 -> PC2 LAN) | via 10.1.0.1 dev eth1 | observed |
| OSPF neighbour loss detected after link down | 4009.7 ms | upper bound, +/- ~71 ms polling (estimate) |
| Route switched to alternate path (convergence) | 4009.7 ms | upper bound, +/- ~71 ms polling (estimate) |
| OSPF adjacency FULL again after link up | 229.6 ms | upper bound, +/- ~71 ms polling (estimate) |
| Route restored to direct path after link up | 289.2 ms | upper bound, +/- ~71 ms polling (estimate) |
| Kernel FIB: PC2 LAN via alternate path (ip monitor) | 3989.1 ms | event-driven, ~1-10 ms (docker exec stream latency) |
| Kernel FIB: PC2 LAN back on direct link (ip monitor) | 251.3 ms | event-driven, ~1-10 ms (docker exec stream latency) |
