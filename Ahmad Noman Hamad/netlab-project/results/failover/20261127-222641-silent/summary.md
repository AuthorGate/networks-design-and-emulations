# Failover Experiment - Measured Results

All values below are computed from timestamps recorded during the run.

| Metric | Value | Precision |
|---|---|---|
| Probes sent / lost | 2500 / 182 (7.28%) | exact count |
| Phase 'before': sent / lost / avg RTT | 398 / 0 / 0.157 ms | exact / exact / measured |
| Phase 'during': sent / lost / avg RTT | 857 / 182 / 0.169 ms | exact / exact / measured |
| Phase 'after': sent / lost / avg RTT | 1245 / 0 / 0.153 ms | exact / exact / measured |
| Outage #1 (t+8.069 s) | 182 lost probes, ~3638.9 ms | +/- 20 ms (probe interval) |
| Normal next-hop (r2 -> PC2 LAN) | via 10.1.0.10 dev eth2 | observed |
| Failover next-hop (r2 -> PC2 LAN) | via 10.1.0.1 dev eth1 | observed |
| OSPF neighbour loss detected after link down | 3734.1 ms | upper bound, +/- ~46 ms polling (estimate) |
| Route switched to alternate path (convergence) | 3734.1 ms | upper bound, +/- ~46 ms polling (estimate) |
| OSPF adjacency FULL again after link up | 580.1 ms | upper bound, +/- ~46 ms polling (estimate) |
| Route restored to direct path after link up | 580.1 ms | upper bound, +/- ~46 ms polling (estimate) |
| Kernel FIB: PC2 LAN via alternate path (ip monitor) | 3714.5 ms | event-driven, ~1-10 ms (docker exec stream latency) |
| Kernel FIB: PC2 LAN back on direct link (ip monitor) | 572.5 ms | event-driven, ~1-10 ms (docker exec stream latency) |
