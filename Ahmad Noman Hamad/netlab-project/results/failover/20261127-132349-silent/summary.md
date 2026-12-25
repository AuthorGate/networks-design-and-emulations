# Failover Experiment - Measured Results

All values below are computed from timestamps recorded during the run.

| Metric | Value | Precision |
|---|---|---|
| Probes sent / lost | 2350 / 165 (7.021%) | exact count |
| Phase 'before': sent / lost / avg RTT | 394 / 0 / 0.356 ms | exact / exact / measured |
| Phase 'during': sent / lost / avg RTT | 726 / 165 / 0.344 ms | exact / exact / measured |
| Phase 'after': sent / lost / avg RTT | 1230 / 0 / 0.318 ms | exact / exact / measured |
| Outage #1 (t+8.087 s) | 165 lost probes, ~3302.5 ms | +/- 20 ms (probe interval) |
| Normal next-hop (r2 -> PC2 LAN) | via 10.1.0.10 dev eth2 | observed |
| Failover next-hop (r2 -> PC2 LAN) | via 10.1.0.1 dev eth1 | observed |
| OSPF neighbour loss detected after link down | 3393.7 ms | upper bound, +/- ~92 ms polling (estimate) |
| Route switched to alternate path (convergence) | 3479.9 ms | upper bound, +/- ~92 ms polling (estimate) |
| OSPF adjacency FULL again after link up | 963.7 ms | upper bound, +/- ~92 ms polling (estimate) |
| Route restored to direct path after link up | 1092.3 ms | upper bound, +/- ~92 ms polling (estimate) |
| Kernel FIB: PC2 LAN via alternate path (ip monitor) | 3388.0 ms | event-driven, ~1-10 ms (docker exec stream latency) |
| Kernel FIB: PC2 LAN back on direct link (ip monitor) | 1015.2 ms | event-driven, ~1-10 ms (docker exec stream latency) |
