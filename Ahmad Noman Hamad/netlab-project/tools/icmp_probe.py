#!/usr/bin/env python3
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Sh!Va ICMP prober - runs INSIDE a lab host container (python:alpine).

Sends one ICMP Echo Request every <interval> seconds for <duration> seconds
using a raw socket and prints one CSV line per probe:
    seq,send_epoch,status,rtt_ms
status = OK (reply received within timeout) or LOST.
Container and host share the kernel clock, so timestamps are directly
comparable with the host-side event log written by failover.sh.

Usage (from the host):
  docker exec -i clab-shiva-pc1 python3 - <dst> <interval> <duration> < icmp_probe.py
"""
import os
import select
import socket
import struct
import sys
import time

dst, interval, duration = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
TIMEOUT = 1.0
ident = os.getpid() & 0xFFFF


def csum(data):
    if len(data) % 2:
        data += b"\0"
    s = sum(struct.unpack(f"!{len(data)//2}H", data))
    s = (s >> 16) + (s & 0xFFFF)
    s += s >> 16
    return ~s & 0xFFFF


sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
pending = {}          # seq -> send time
print("seq,send_epoch,status,rtt_ms", flush=True)
start = time.time()
seq = 0
next_send = start
while True:
    now = time.time()
    if now - start < duration and now >= next_send:
        seq += 1
        payload = struct.pack("!d", now) + b"ShiVa-lab" * 4
        hdr = struct.pack("!BBHHH", 8, 0, 0, ident, seq & 0xFFFF)
        pkt = struct.pack("!BBHHH", 8, 0, csum(hdr + payload), ident, seq & 0xFFFF) + payload
        sock.sendto(pkt, (dst, 0))
        pending[seq] = now
        next_send += interval
    # expire probes older than TIMEOUT
    for s in sorted(k for k, t in pending.items() if now - t > TIMEOUT):
        print(f"{s},{pending.pop(s):.6f},LOST,", flush=True)
    if now - start >= duration and not pending:
        break
    r, _, _ = select.select([sock], [], [], 0.005)
    if r:
        data, addr = sock.recvfrom(2048)
        ihl = (data[0] & 0x0F) * 4
        typ, _, _, rid, rseq = struct.unpack("!BBHHH", data[ihl:ihl + 8])
        if typ == 0 and rid == ident and addr[0] == dst:
            # map 16-bit seq back to the pending entry
            for s in list(pending):
                if s & 0xFFFF == rseq:
                    t = pending.pop(s)
                    print(f"{s},{t:.6f},OK,{(time.time() - t) * 1000:.3f}", flush=True)
                    break
