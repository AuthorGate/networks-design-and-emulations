# Packet Capture Analysis (observed data only)

Decoded with `tcpdump -nn -tt -v -r <file>` on the Ubuntu host.

## `failover-20261127-132349-silent-r1-eth1.pcap`

Total packets: **1325**

| Packet type | Count |
|---|---|
| ICMP Echo Reply | 606 |
| ICMP Echo Request | 606 |
| ICMP other | 5 |
| OSPF Hello | 100 |
| OSPF LS-Ack | 3 |
| OSPF LS-Update | 5 |

OSPF sources: 10.1.0.1, 10.1.0.2  
OSPF destinations: 224.0.0.5 (108)  
OSPF IP TTL values seen: 1

First example of each observed type:

```
[ICMP Echo Reply] 1795785842.866089 IP (tos 0x0, ttl 62, id 10763, offset 0, flags [none], proto ICMP (1), length 72) 172.16.1.5 > 172.16.0.4: ICMP echo reply, id 147, seq 563, length 52
[ICMP Echo Request] 1795785842.866052 IP (tos 0x0, ttl 63, id 32671, offset 0, flags [DF], proto ICMP (1), length 72) 172.16.0.4 > 172.16.1.5: ICMP echo request, id 147, seq 563, length 52
[ICMP other] 1795785845.833810 IP (tos 0xc0, ttl 64, id 11549, offset 0, flags [none], proto ICMP (1), length 74) 10.1.0.1 > 172.16.0.4: ICMP time exceeded in-transit, length 54 IP (tos 0x0, ttl 1, id 20741, offset 0, flags [DF], proto UDP (17), length 46) 172.16.0.4.45678 > 172.16.1.5.33436: UDP, length 18
[OSPF Hello] 1795785830.691860 IP (tos 0xc0, ttl 1, id 34052, offset 0, flags [none], proto OSPF (89), length 68) 10.1.0.1 > 224.0.0.5: OSPFv2, Hello, length 48 Router-ID 10.0.0.1, Backbone Area, Authentication Type: none (0) Options [External] Hello Timer 1s, Dead Timer 4s, Mask 255.255.255.252, Priority 1 Neighbor List: 10.0.0.2
[OSPF LS-Ack] 1795785843.835407 IP (tos 0xc0, ttl 1, id 34082, offset 0, flags [none], proto OSPF (89), length 64) 10.1.0.1 > 224.0.0.5: OSPFv2, LS-Ack, length 44 Router-ID 10.0.0.1, Backbone Area, Authentication Type: none (0) Advertising Router 10.0.0.2, seq 0x8000000d, age 1s, length 64 Router LSA (1), LSA-ID: 10.0.0.2 Options: [External]
[OSPF LS-Update] 1795785842.834378 IP (tos 0xc0, ttl 1, id 34070, offset 0, flags [none], proto OSPF (89), length 132) 10.1.0.2 > 224.0.0.5: OSPFv2, LS-Update, length 112 Router-ID 10.0.0.2, Backbone Area, Authentication Type: none (0), 1 LSA LSA #1 Advertising Router 10.0.0.2, seq 0x8000000d, age 1s, length 64 Router LSA (1), LSA-ID: 10.0.0.2 Options: [External] Router LSA Options: [none] Stub Network: 10.0.0.2, 
```

Capture span: 49.27 s
  - Hello interval from 10.1.0.1: avg 1.001 s over 49 gaps
  - Hello interval from 10.1.0.2: avg 1.001 s over 49 gaps

## `failover-20261127-132349-silent-r1-eth2.pcap`

Total packets: **1325**

| Packet type | Count |
|---|---|
| ICMP Echo Reply | 606 |
| ICMP Echo Request | 606 |
| ICMP other | 5 |
| OSPF Hello | 100 |
| OSPF LS-Ack | 4 |
| OSPF LS-Update | 4 |

OSPF sources: 10.1.0.5, 10.1.0.6  
OSPF destinations: 224.0.0.5 (108)  
OSPF IP TTL values seen: 1

First example of each observed type:

```
[ICMP Echo Reply] 1795785842.866086 IP (tos 0x0, ttl 63, id 10763, offset 0, flags [none], proto ICMP (1), length 72) 172.16.1.5 > 172.16.0.4: ICMP echo reply, id 147, seq 563, length 52
[ICMP Echo Request] 1795785842.866066 IP (tos 0x0, ttl 62, id 32671, offset 0, flags [DF], proto ICMP (1), length 72) 172.16.0.4 > 172.16.1.5: ICMP echo request, id 147, seq 563, length 52
[ICMP other] 1795785845.833842 IP (tos 0xc0, ttl 64, id 9285, offset 0, flags [none], proto ICMP (1), length 74) 10.1.0.6 > 172.16.0.4: ICMP time exceeded in-transit, length 54 IP (tos 0x0, ttl 1, id 20742, offset 0, flags [DF], proto UDP (17), length 46) 172.16.0.4.45678 > 172.16.1.5.33437: UDP, length 18
[OSPF Hello] 1795785830.691944 IP (tos 0xc0, ttl 1, id 34053, offset 0, flags [none], proto OSPF (89), length 68) 10.1.0.5 > 224.0.0.5: OSPFv2, Hello, length 48 Router-ID 10.0.0.1, Backbone Area, Authentication Type: none (0) Options [External] Hello Timer 1s, Dead Timer 4s, Mask 255.255.255.252, Priority 1 Neighbor List: 10.0.0.3
[OSPF LS-Ack] 1795785843.835616 IP (tos 0xc0, ttl 1, id 34080, offset 0, flags [none], proto OSPF (89), length 64) 10.1.0.6 > 224.0.0.5: OSPFv2, LS-Ack, length 44 Router-ID 10.0.0.3, Backbone Area, Authentication Type: none (0) Advertising Router 10.0.0.2, seq 0x8000000d, age 2s, length 64 Router LSA (1), LSA-ID: 10.0.0.2 Options: [External]
[OSPF LS-Update] 1795785842.834567 IP (tos 0xc0, ttl 1, id 34078, offset 0, flags [none], proto OSPF (89), length 132) 10.1.0.5 > 224.0.0.5: OSPFv2, LS-Update, length 112 Router-ID 10.0.0.1, Backbone Area, Authentication Type: none (0), 1 LSA LSA #1 Advertising Router 10.0.0.2, seq 0x8000000d, age 2s, length 64 Router LSA (1), LSA-ID: 10.0.0.2 Options: [External] Router LSA Options: [none] Stub Network: 10.0.0.2, 
```

Capture span: 49.18 s
  - Hello interval from 10.1.0.5: avg 1.001 s over 49 gaps
  - Hello interval from 10.1.0.6: avg 1.001 s over 49 gaps

## `failover-20261127-132349-silent-r2-eth1.pcap`

Total packets: **1325**

| Packet type | Count |
|---|---|
| ICMP Echo Reply | 606 |
| ICMP Echo Request | 606 |
| ICMP other | 5 |
| OSPF Hello | 100 |
| OSPF LS-Ack | 3 |
| OSPF LS-Update | 5 |

OSPF sources: 10.1.0.1, 10.1.0.2  
OSPF destinations: 224.0.0.5 (108)  
OSPF IP TTL values seen: 1

First example of each observed type:

```
[ICMP Echo Reply] 1795785842.866089 IP (tos 0x0, ttl 62, id 10763, offset 0, flags [none], proto ICMP (1), length 72) 172.16.1.5 > 172.16.0.4: ICMP echo reply, id 147, seq 563, length 52
[ICMP Echo Request] 1795785842.866047 IP (tos 0x0, ttl 63, id 32671, offset 0, flags [DF], proto ICMP (1), length 72) 172.16.0.4 > 172.16.1.5: ICMP echo request, id 147, seq 563, length 52
[ICMP other] 1795785845.833812 IP (tos 0xc0, ttl 64, id 11549, offset 0, flags [none], proto ICMP (1), length 74) 10.1.0.1 > 172.16.0.4: ICMP time exceeded in-transit, length 54 IP (tos 0x0, ttl 1, id 20741, offset 0, flags [DF], proto UDP (17), length 46) 172.16.0.4.45678 > 172.16.1.5.33436: UDP, length 18
[OSPF Hello] 1795785830.691872 IP (tos 0xc0, ttl 1, id 34052, offset 0, flags [none], proto OSPF (89), length 68) 10.1.0.1 > 224.0.0.5: OSPFv2, Hello, length 48 Router-ID 10.0.0.1, Backbone Area, Authentication Type: none (0) Options [External] Hello Timer 1s, Dead Timer 4s, Mask 255.255.255.252, Priority 1 Neighbor List: 10.0.0.2
[OSPF LS-Ack] 1795785843.835414 IP (tos 0xc0, ttl 1, id 34082, offset 0, flags [none], proto OSPF (89), length 64) 10.1.0.1 > 224.0.0.5: OSPFv2, LS-Ack, length 44 Router-ID 10.0.0.1, Backbone Area, Authentication Type: none (0) Advertising Router 10.0.0.2, seq 0x8000000d, age 1s, length 64 Router LSA (1), LSA-ID: 10.0.0.2 Options: [External]
[OSPF LS-Update] 1795785842.834373 IP (tos 0xc0, ttl 1, id 34070, offset 0, flags [none], proto OSPF (89), length 132) 10.1.0.2 > 224.0.0.5: OSPFv2, LS-Update, length 112 Router-ID 10.0.0.2, Backbone Area, Authentication Type: none (0), 1 LSA LSA #1 Advertising Router 10.0.0.2, seq 0x8000000d, age 1s, length 64 Router LSA (1), LSA-ID: 10.0.0.2 Options: [External] Router LSA Options: [none] Stub Network: 10.0.0.2, 
```

Capture span: 49.27 s
  - Hello interval from 10.1.0.1: avg 1.001 s over 49 gaps
  - Hello interval from 10.1.0.2: avg 1.001 s over 49 gaps

## `failover-20261127-132349-silent-r2-eth2.pcap`

Total packets: **3241**

| Packet type | Count |
|---|---|
| ICMP Echo Reply | 1579 |
| ICMP Echo Request | 1579 |
| ICMP other | 4 |
| OSPF Database Description | 5 |
| OSPF Hello | 70 |
| OSPF LS-Ack | 1 |
| OSPF LS-Update | 3 |

OSPF sources: 10.1.0.10, 10.1.0.9  
OSPF destinations: 224.0.0.5 (79)  
OSPF IP TTL values seen: 1

First example of each observed type:

```
[ICMP Echo Reply] 1795785831.622577 IP (tos 0x0, ttl 63, id 3469, offset 0, flags [none], proto ICMP (1), length 72) 172.16.1.5 > 172.16.0.4: ICMP echo reply, id 147, seq 1, length 52
[ICMP Echo Request] 1795785831.622551 IP (tos 0x0, ttl 63, id 26858, offset 0, flags [DF], proto ICMP (1), length 72) 172.16.0.4 > 172.16.1.5: ICMP echo request, id 147, seq 1, length 52
[ICMP other] 1795785858.698500 IP (tos 0xc0, ttl 64, id 44338, offset 0, flags [none], proto ICMP (1), length 74) 10.1.0.10 > 172.16.0.4: ICMP time exceeded in-transit, length 54 IP (tos 0x0, ttl 1, id 14572, offset 0, flags [DF], proto UDP (17), length 46) 172.16.0.4.48278 > 172.16.1.5.33436: UDP, length 18
[OSPF Database Description] 1795785854.954832 IP (tos 0xc0, ttl 1, id 34103, offset 0, flags [none], proto OSPF (89), length 52) 10.1.0.10 > 224.0.0.5: OSPFv2, Database Description, length 32 Router-ID 10.0.0.3, Backbone Area, Authentication Type: none (0) Options [External], DD Flags [Init, More, Master], MTU: 1500, Sequence: 0x61920f96
[OSPF Hello] 1795785830.823591 IP (tos 0xc0, ttl 1, id 34051, offset 0, flags [none], proto OSPF (89), length 68) 10.1.0.10 > 224.0.0.5: OSPFv2, Hello, length 48 Router-ID 10.0.0.3, Backbone Area, Authentication Type: none (0) Options [External] Hello Timer 1s, Dead Timer 4s, Mask 255.255.255.252, Priority 1 Neighbor List: 10.0.0.2
[OSPF LS-Ack] 1795785855.958931 IP (tos 0xc0, ttl 1, id 34106, offset 0, flags [none], proto OSPF (89), length 64) 10.1.0.9 > 224.0.0.5: OSPFv2, LS-Ack, length 44 Router-ID 10.0.0.2, Backbone Area, Authentication Type: none (0) Advertising Router 10.0.0.3, seq 0x8000000e, age 1s, length 76 Router LSA (1), LSA-ID: 10.0.0.3 Options: [External]
[OSPF LS-Update] 1795785854.956528 IP (tos 0xc0, ttl 1, id 34106, offset 0, flags [none], proto OSPF (89), length 144) 10.1.0.10 > 224.0.0.5: OSPFv2, LS-Update, length 124 Router-ID 10.0.0.3, Backbone Area, Authentication Type: none (0), 1 LSA LSA #1 Advertising Router 10.0.0.3, seq 0x8000000e, age 1s, length 76 Router LSA (1), LSA-ID: 10.0.0.3 Options: [External] Router LSA Options: [none] Stub Network: 10.0.0.3,
```

Capture span: 49.15 s
  - Hello interval from 10.1.0.10: avg 1.443 s over 34 gaps
  - Hello interval from 10.1.0.9: avg 1.442 s over 34 gaps

