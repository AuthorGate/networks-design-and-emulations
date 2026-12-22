# Packet Capture Analysis (observed data only)

Decoded with `tcpdump -nn -tt -v -r <file>` on the Ubuntu host.

## `failover-20261127-130840-link-r1-eth1.pcap`

Total packets: **2024**

| Packet type | Count |
|---|---|
| ICMP Echo Reply | 948 |
| ICMP Echo Request | 948 |
| ICMP other | 5 |
| OSPF Hello | 106 |
| OSPF LS-Ack | 8 |
| OSPF LS-Update | 9 |

OSPF sources: 10.1.0.1, 10.1.0.2  
OSPF destinations: 224.0.0.5 (123)  
OSPF IP TTL values seen: 1

First example of each observed type:

```
[ICMP Echo Reply] 1795784930.932418 IP (tos 0x0, ttl 62, id 14828, offset 0, flags [none], proto ICMP (1), length 72) 172.16.1.5 > 172.16.0.4: ICMP echo reply, id 133, seq 401, length 52
[ICMP Echo Request] 1795784930.932360 IP (tos 0x0, ttl 63, id 36077, offset 0, flags [DF], proto ICMP (1), length 72) 172.16.0.4 > 172.16.1.5: ICMP echo request, id 133, seq 401, length 52
[ICMP other] 1795784933.611887 IP (tos 0xc0, ttl 64, id 11859, offset 0, flags [none], proto ICMP (1), length 74) 10.1.0.1 > 172.16.0.4: ICMP time exceeded in-transit, length 54 IP (tos 0x0, ttl 1, id 36412, offset 0, flags [DF], proto UDP (17), length 46) 172.16.0.4.39713 > 172.16.1.5.33436: UDP, length 18
[OSPF Hello] 1795784921.769036 IP (tos 0xc0, ttl 1, id 33061, offset 0, flags [none], proto OSPF (89), length 68) 10.1.0.2 > 224.0.0.5: OSPFv2, Hello, length 48 Router-ID 10.0.0.2, Backbone Area, Authentication Type: none (0) Options [External] Hello Timer 1s, Dead Timer 4s, Mask 255.255.255.252, Priority 1 Neighbor List: 10.0.0.1
[OSPF LS-Ack] 1795784931.904712 IP (tos 0xc0, ttl 1, id 33086, offset 0, flags [none], proto OSPF (89), length 64) 10.1.0.1 > 224.0.0.5: OSPFv2, LS-Ack, length 44 Router-ID 10.0.0.1, Backbone Area, Authentication Type: none (0) Advertising Router 10.0.0.2, seq 0x8000000d, age 1s, length 52 Router LSA (1), LSA-ID: 10.0.0.2 Options: [External]
[OSPF LS-Update] 1795784930.903019 IP (tos 0xc0, ttl 1, id 33081, offset 0, flags [none], proto OSPF (89), length 192) 10.1.0.2 > 224.0.0.5: OSPFv2, LS-Update, length 172 Router-ID 10.0.0.2, Backbone Area, Authentication Type: none (0), 2 LSAs LSA #1 Advertising Router 10.0.0.2, seq 0x8000000d, age 1s, length 52 Router LSA (1), LSA-ID: 10.0.0.2 Options: [External] Router LSA Options: [none] Stub Network: 10.0.0.2,
```

Capture span: 52.07 s
  - Hello interval from 10.1.0.2: avg 1.001 s over 52 gaps
  - Hello interval from 10.1.0.1: avg 1.001 s over 52 gaps

## `failover-20261127-130840-link-r1-eth2.pcap`

Total packets: **2023**

| Packet type | Count |
|---|---|
| ICMP Echo Reply | 948 |
| ICMP Echo Request | 948 |
| ICMP other | 5 |
| OSPF Hello | 105 |
| OSPF LS-Ack | 8 |
| OSPF LS-Update | 9 |

OSPF sources: 10.1.0.5, 10.1.0.6  
OSPF destinations: 224.0.0.5 (122)  
OSPF IP TTL values seen: 1

First example of each observed type:

```
[ICMP Echo Reply] 1795784930.932414 IP (tos 0x0, ttl 63, id 14828, offset 0, flags [none], proto ICMP (1), length 72) 172.16.1.5 > 172.16.0.4: ICMP echo reply, id 133, seq 401, length 52
[ICMP Echo Request] 1795784930.932384 IP (tos 0x0, ttl 62, id 36077, offset 0, flags [DF], proto ICMP (1), length 72) 172.16.0.4 > 172.16.1.5: ICMP echo request, id 133, seq 401, length 52
[ICMP other] 1795784933.612068 IP (tos 0xc0, ttl 64, id 49255, offset 0, flags [none], proto ICMP (1), length 74) 10.1.0.6 > 172.16.0.4: ICMP time exceeded in-transit, length 54 IP (tos 0x0, ttl 1, id 36413, offset 0, flags [DF], proto UDP (17), length 46) 172.16.0.4.39713 > 172.16.1.5.33437: UDP, length 18
[OSPF Hello] 1795784922.638949 IP (tos 0xc0, ttl 1, id 33059, offset 0, flags [none], proto OSPF (89), length 68) 10.1.0.6 > 224.0.0.5: OSPFv2, Hello, length 48 Router-ID 10.0.0.3, Backbone Area, Authentication Type: none (0) Options [External] Hello Timer 1s, Dead Timer 4s, Mask 255.255.255.252, Priority 1 Neighbor List: 10.0.0.1
[OSPF LS-Ack] 1795784931.904605 IP (tos 0xc0, ttl 1, id 33080, offset 0, flags [none], proto OSPF (89), length 64) 10.1.0.6 > 224.0.0.5: OSPFv2, LS-Ack, length 44 Router-ID 10.0.0.3, Backbone Area, Authentication Type: none (0) Advertising Router 10.0.0.2, seq 0x8000000d, age 2s, length 52 Router LSA (1), LSA-ID: 10.0.0.2 Options: [External]
[OSPF LS-Update] 1795784930.904254 IP (tos 0xc0, ttl 1, id 33082, offset 0, flags [none], proto OSPF (89), length 120) 10.1.0.5 > 224.0.0.5: OSPFv2, LS-Update, length 100 Router-ID 10.0.0.1, Backbone Area, Authentication Type: none (0), 1 LSA LSA #1 Advertising Router 10.0.0.2, seq 0x8000000d, age 2s, length 52 Router LSA (1), LSA-ID: 10.0.0.2 Options: [External] Router LSA Options: [none] Stub Network: 10.0.0.2, 
```

Capture span: 52.04 s
  - Hello interval from 10.1.0.6: avg 1.001 s over 52 gaps
  - Hello interval from 10.1.0.5: avg 1.001 s over 51 gaps

## `failover-20261127-130840-link-r2-eth1.pcap`

Total packets: **2024**

| Packet type | Count |
|---|---|
| ICMP Echo Reply | 948 |
| ICMP Echo Request | 948 |
| ICMP other | 5 |
| OSPF Hello | 106 |
| OSPF LS-Ack | 8 |
| OSPF LS-Update | 9 |

OSPF sources: 10.1.0.1, 10.1.0.2  
OSPF destinations: 224.0.0.5 (123)  
OSPF IP TTL values seen: 1

First example of each observed type:

```
[ICMP Echo Reply] 1795784930.932418 IP (tos 0x0, ttl 62, id 14828, offset 0, flags [none], proto ICMP (1), length 72) 172.16.1.5 > 172.16.0.4: ICMP echo reply, id 133, seq 401, length 52
[ICMP Echo Request] 1795784930.932354 IP (tos 0x0, ttl 63, id 36077, offset 0, flags [DF], proto ICMP (1), length 72) 172.16.0.4 > 172.16.1.5: ICMP echo request, id 133, seq 401, length 52
[ICMP other] 1795784933.611889 IP (tos 0xc0, ttl 64, id 11859, offset 0, flags [none], proto ICMP (1), length 74) 10.1.0.1 > 172.16.0.4: ICMP time exceeded in-transit, length 54 IP (tos 0x0, ttl 1, id 36412, offset 0, flags [DF], proto UDP (17), length 46) 172.16.0.4.39713 > 172.16.1.5.33436: UDP, length 18
[OSPF Hello] 1795784922.770494 IP (tos 0xc0, ttl 1, id 33063, offset 0, flags [none], proto OSPF (89), length 68) 10.1.0.2 > 224.0.0.5: OSPFv2, Hello, length 48 Router-ID 10.0.0.2, Backbone Area, Authentication Type: none (0) Options [External] Hello Timer 1s, Dead Timer 4s, Mask 255.255.255.252, Priority 1 Neighbor List: 10.0.0.1
[OSPF LS-Ack] 1795784931.904715 IP (tos 0xc0, ttl 1, id 33086, offset 0, flags [none], proto OSPF (89), length 64) 10.1.0.1 > 224.0.0.5: OSPFv2, LS-Ack, length 44 Router-ID 10.0.0.1, Backbone Area, Authentication Type: none (0) Advertising Router 10.0.0.2, seq 0x8000000d, age 1s, length 52 Router LSA (1), LSA-ID: 10.0.0.2 Options: [External]
[OSPF LS-Update] 1795784930.903013 IP (tos 0xc0, ttl 1, id 33081, offset 0, flags [none], proto OSPF (89), length 192) 10.1.0.2 > 224.0.0.5: OSPFv2, LS-Update, length 172 Router-ID 10.0.0.2, Backbone Area, Authentication Type: none (0), 2 LSAs LSA #1 Advertising Router 10.0.0.2, seq 0x8000000d, age 1s, length 52 Router LSA (1), LSA-ID: 10.0.0.2 Options: [External] Router LSA Options: [none] Stub Network: 10.0.0.2,
```

Capture span: 52.07 s
  - Hello interval from 10.1.0.2: avg 1.001 s over 52 gaps
  - Hello interval from 10.1.0.1: avg 1.001 s over 52 gaps

