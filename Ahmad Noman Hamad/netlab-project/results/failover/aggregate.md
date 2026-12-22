# Failover experiments - all measured runs

| Run | Mode | Probes sent | Lost | Loss % | Outage (ms, +/-20) | Failover FIB (ms) | Restore FIB (ms) |
|---|---|---|---|---|---|---|---|
| 20261127-130840-link | link | 2500 | 1 | 0.04 | 20.0 | 123.8 | 5114.8 |
| 20261127-131024-link | link | 2250 | 1 | 0.044 | 20.0 | 114.2 | 1108.4 |
| 20261127-131128-link | link | 2250 | 1 | 0.044 | 20.0 | 126.0 | 1100.6 |
| 20261127-131218-link | link | 2250 | 1 | 0.044 | 20.0 | 89.0 | 1093.2 |
| 20261127-131308-link | link | 2250 | 1 | 0.044 | 20.0 | 113.1 | 1110.5 |
| 20261127-131415-silent | silent | 2500 | 195 | 7.8 | 3899.5 | 3989.1 | 251.3 |
| 20261127-131659-link | link | 2450 | 2 | 0.082 | 38.2 | 110.8 | 1139.3 |
| 20261127-131917-link | link | 2500 | 1 | 0.04 | 20.0 | 119.7 | 1103.9 |
| 20261127-132012-silent | silent | 2500 | 164 | 6.56 | 3280.1 | 3376.9 | 1084.0 |
| 20261127-132349-silent | silent | 2350 | 165 | 7.021 | 3302.5 | 3388.0 | 1015.2 |

## Statistics (min / median / max)

| Mode | Metric | n | min | median | max |
|---|---|---|---|---|---|
| link | lost | 7 | 1 | 1 | 2 |
| link | outage_ms | 7 | 20.0 | 20.0 | 38.2 |
| link | failover_fib_ms | 7 | 89.0 | 114.2 | 126.0 |
| link | restore_fib_ms | 7 | 1093.2 | 1108.4 | 5114.8 |
| silent | lost | 3 | 164 | 165 | 195 |
| silent | outage_ms | 3 | 3280.1 | 3302.5 | 3899.5 |
| silent | failover_fib_ms | 3 | 3376.9 | 3388.0 | 3989.1 |
| silent | restore_fib_ms | 3 | 251.3 | 1015.2 | 1084.0 |

## Measurement precision (read before quoting numbers)

- **Packet loss / outage**: exact probe counts; duration resolution = probe interval (20 ms).
- **'link_down' / 'link_up' timestamps** are taken on the host *just before* the `docker exec`
  that changes the link. Measured docker exec latency over 10 runs: min 50 ms avg 57 ms max 65 ms. The link therefore really changes state about
  50-65 ms after the logged event, so the FIB times above are **upper bounds that include ~57 ms
  of command start-up latency**. The lost probes were sent 52-93 ms after the logged link_down,
  which matches this offset.
- Estimated true convergence after physical link loss (link mode): FIB time minus ~57 ms,
  i.e. roughly **30-70 ms**, consistent with only 1-2 lost probes (20-40 ms).
- Silent mode is dominated by the **OSPF dead interval (4 s)**. The dead timer restarts at every
  received Hello (sent every 1 s), so detection must take between dead - hello = 3 s and dead = 4 s
  after the failure. Measured silent outages: 3.90 s, 3.28 s, 3.30 s - all inside this window.
- Link-mode recovery (~1.1 s) is about **one OSPF hello interval (1 s)**: the adjacency
  waits for the neighbour's next Hello (see ospf-debug-logs/). One run (130840) took 5.1 s; its
  capture shows R2 re-originating its router-LSA 5 s after link-up. The cause was not
  identified, and a repeat after a controlled restart (131659) gave a normal 1.14 s.
