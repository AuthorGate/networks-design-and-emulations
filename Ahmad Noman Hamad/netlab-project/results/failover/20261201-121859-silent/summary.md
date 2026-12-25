# Failover Experiment - Measured Results

All values below are computed from timestamps recorded during the run.

| Metric | Value | Precision |
|---|---|---|
| Probes sent / lost | 2500 / 175 (7.0%) | exact count |
| Phase 'before': sent / lost / avg RTT | 398 / 0 / 0.236 ms | exact / exact / measured |
| Phase 'during': sent / lost / avg RTT | 861 / 175 / 0.249 ms | exact / exact / measured |
| Phase 'after': sent / lost / avg RTT | 1241 / 0 / 0.225 ms | exact / exact / measured |
| Outage #1 (t+8.087 s) | 175 lost probes, ~3502.8 ms | +/- 20 ms (probe interval) |
| Normal next-hop (r2 -> PC2 LAN) | via 10.1.0.10 dev eth2 | observed |
| Failover next-hop (r2 -> PC2 LAN) | via 10.1.0.1 dev eth1 | observed |
| OSPF neighbour loss detected after link down | 3592.5 ms | upper bound, +/- ~61 ms polling (estimate) |
| Route switched to alternate path (convergence) | 3661.1 ms | upper bound, +/- ~61 ms polling (estimate) |
| OSPF adjacency FULL again after link up | 1386.6 ms | upper bound, +/- ~61 ms polling (estimate) |
| Route restored to direct path after link up | 1386.6 ms | upper bound, +/- ~61 ms polling (estimate) |
| Kernel FIB: PC2 LAN via alternate path (ip monitor) | 3582.4 ms | event-driven, ~1-10 ms (docker exec stream latency) |
| Kernel FIB: PC2 LAN back on direct link (ip monitor) | 1377.2 ms | event-driven, ~1-10 ms (docker exec stream latency) |
