# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Continuous PC1 -> PC2 ICMP probe using the project's own tools/icmp_probe.py
(raw-socket prober executed inside the pc1 container, exactly like
scripts/failover.sh does). Results are real measurements."""
from __future__ import annotations

import asyncio
import collections
import time
from typing import Optional

from . import config, topology
from .hub import hub
from .runner import dexec, run, safe_token, container

MARKER = "shiva-web-ping"       # extra argv to identify (and stop) our prober inside pc1


class PingManager:
    def __init__(self) -> None:
        self.proc: Optional[asyncio.subprocess.Process] = None
        self.task: Optional[asyncio.Task] = None
        self.reset_stats()

    def reset_stats(self) -> None:
        self.running = False
        self.started: Optional[float] = None
        self.interval = 0.1
        self.dst: Optional[str] = None
        self.sent = self.received = self.lost = 0
        self.rtt_sum = 0.0
        self.rtt_min: Optional[float] = None
        self.rtt_max: Optional[float] = None
        self.last_rtt: Optional[float] = None
        self.samples: collections.deque = collections.deque(maxlen=3000)
        self.outages: list[dict] = []
        self._buf: dict[int, tuple] = {}
        self._next = 1
        self._in_loss: Optional[float] = None
        self._loss_count = 0
        self._last_ok: Optional[float] = None
        self._pending_pub: list = []
        self.error: Optional[str] = None

    def stats(self) -> dict:
        return {"running": self.running, "started": self.started, "interval_ms": round(self.interval * 1000),
                "dst": self.dst, "src": "pc1", "sent": self.sent, "received": self.received, "lost": self.lost,
                "loss_pct": round(100 * self.lost / self.sent, 3) if self.sent else 0.0,
                "rtt_avg_ms": round(self.rtt_sum / self.received, 3) if self.received else None,
                "rtt_min_ms": self.rtt_min, "rtt_max_ms": self.rtt_max, "rtt_last_ms": self.last_rtt,
                "outages": self.outages[-20:], "in_outage_since": self._in_loss, "error": self.error,
                "resolution_ms": round(self.interval * 1000)}

    async def start(self, interval: float, duration: int) -> dict:
        if self.running:
            raise RuntimeError("continuous ping already running")
        topo = topology.static()
        self.reset_stats()
        self.interval = interval
        self.dst = safe_token(topology.node(topo, "pc2")["interfaces"][0]["ip"].split("/")[0])
        script = (config.TOOLS_DIR / "icmp_probe.py").read_bytes()
        self.proc = await asyncio.create_subprocess_exec(
            "docker", "exec", "-i", container("pc1"), "python3", "-", self.dst, str(interval), str(duration), MARKER,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            start_new_session=True)
        assert self.proc.stdin
        self.proc.stdin.write(script)
        await self.proc.stdin.drain()
        self.proc.stdin.close()
        self.running, self.started = True, time.time()
        self.task = asyncio.create_task(self._read(), name="ping-reader")
        hub.event("ping_start", f"Continuous ping started: PC1 -> PC2 ({self.dst}), one probe every "
                  f"{interval * 1000:.0f} ms (tools/icmp_probe.py inside pc1)", node="pc1", severity="info")
        return self.stats()

    async def _read(self) -> None:
        assert self.proc and self.proc.stdout
        flusher = asyncio.create_task(self._flush_loop())
        try:
            while True:
                line = await self.proc.stdout.readline()
                if not line:
                    break
                parts = line.decode(errors="replace").strip().split(",")
                if len(parts) != 4 or not parts[0].isdigit():
                    continue
                seq, t, status = int(parts[0]), float(parts[1]), parts[2]
                rtt = float(parts[3]) if parts[3] else None
                self._buf[seq] = (t, status, rtt)
                while self._next in self._buf:              # process strictly in sequence order
                    self._process(self._next, *self._buf.pop(self._next))
                    self._next += 1
            await self.proc.wait()
            err = (await self.proc.stderr.read()).decode(errors="replace").strip() if self.proc.stderr else ""
            if self.proc.returncode not in (0, None, -15, 143) and err:
                self.error = err[-300:]
        finally:
            flusher.cancel()
            self._publish()
            was = self.running
            self.running = False
            if self._in_loss is not None:
                self.outages.append({"start": self._in_loss, "end": None, "lost": self._loss_count,
                                     "duration_ms": None, "open": True})
                self._in_loss = None
            if was:
                hub.event("ping_stop", f"Continuous ping stopped: sent {self.sent}, received {self.received}, "
                          f"lost {self.lost} ({self.stats()['loss_pct']}%)", node="pc1", severity="info")
            hub.publish({"type": "ping_stats", "stats": self.stats()})

    def _process(self, seq: int, t: float, status: str, rtt: Optional[float]) -> None:
        self.sent += 1
        if status == "OK":
            self.received += 1
            self.last_rtt = rtt
            if rtt is not None:
                self.rtt_sum += rtt
                self.rtt_min = rtt if self.rtt_min is None else min(self.rtt_min, rtt)
                self.rtt_max = rtt if self.rtt_max is None else max(self.rtt_max, rtt)
            if self._in_loss is not None:
                dur = (t - self._in_loss) * 1000
                o = {"start": self._in_loss, "end": t, "lost": self._loss_count, "duration_ms": round(dur, 1),
                     "open": False}
                self.outages.append(o)
                hub.event("ping_recovered", f"PC1->PC2 connectivity restored: {self._loss_count} probes lost, "
                          f"outage ~{dur:.0f} ms (+/-{self.interval * 1000:.0f} ms)", node="pc1", ts=t,
                          severity="ok", data=o)
                self._in_loss, self._loss_count = None, 0
            self._last_ok = t
        else:
            self.lost += 1
            if self._in_loss is None:
                self._in_loss = t
                hub.event("ping_loss", "PC1->PC2 probe lost - connectivity outage started", node="pc1", ts=t,
                          severity="error", data={"seq": seq})
            self._loss_count += 1
        s = {"seq": seq, "t": t, "ok": status == "OK", "rtt": rtt}
        self.samples.append(s)
        self._pending_pub.append(s)

    def _publish(self) -> None:
        if self._pending_pub:
            hub.publish({"type": "ping", "samples": self._pending_pub, "stats": self.stats()})
            self._pending_pub = []

    async def _flush_loop(self) -> None:
        while True:
            await asyncio.sleep(0.3)
            self._publish()

    async def stop(self) -> dict:
        p = self.proc
        if p and p.returncode is None:
            # killing the docker client does not stop the prober inside the container
            await dexec("pc1", ["pkill", "-f", MARKER], 5)
            try:
                await asyncio.wait_for(p.wait(), 4)
            except asyncio.TimeoutError:
                try:
                    import os, signal
                    os.killpg(p.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
        if self.task:
            try:
                await asyncio.wait_for(self.task, 5)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                pass
        return self.stats()

    def recent(self, n: int = 1500) -> list:
        return list(self.samples)[-n:]


ping = PingManager()
