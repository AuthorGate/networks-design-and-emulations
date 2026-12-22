# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""WebSocket fan-out hub, observed-event log and audit log."""
from __future__ import annotations

import asyncio
import collections
import json
import os
import time
from typing import Any, Optional

from . import config


class Hub:
    def __init__(self) -> None:
        self.clients: set[asyncio.Queue] = set()
        self.events: collections.deque = collections.deque(maxlen=600)
        self.oplog: collections.deque = collections.deque(maxlen=800)
        self._seq = 0

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        self.clients.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self.clients.discard(q)

    def publish(self, msg: dict[str, Any]) -> None:
        for q in list(self.clients):
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:          # slow client: drop oldest
                try:
                    q.get_nowait()
                    q.put_nowait(msg)
                except (asyncio.QueueEmpty, asyncio.QueueFull):
                    pass

    def event(self, kind: str, message: str, *, node: Optional[str] = None, ts: Optional[float] = None,
              severity: str = "info", data: Optional[dict] = None, source: str = "observed") -> dict:
        """Record an OBSERVED event (something the backend actually measured)."""
        self._seq += 1
        ev = {"id": self._seq, "ts": ts if ts is not None else time.time(), "kind": kind, "message": message,
              "node": node, "severity": severity, "data": data or {}, "source": source}
        self.events.append(ev)
        self.publish({"type": "event", "event": ev})
        return ev

    def log_line(self, op: str, line: str) -> None:
        item = {"ts": time.time(), "op": op, "line": line}
        self.oplog.append(item)
        self.publish({"type": "oplog", **item})


class Audit:
    """Append-only JSON-lines audit log, kept outside the submission directory."""

    def __init__(self, path=config.AUDIT_LOG) -> None:
        self.path = path

    def write(self, action: str, *, client: str = "-", ok: Optional[bool] = None, detail: Any = None) -> None:
        rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "epoch": round(time.time(), 3), "client": client,
               "action": action, "ok": ok, "detail": detail}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, default=str) + "\n")
        except OSError:
            pass

    def tail(self, n: int = 200) -> list[dict]:
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()[-n:]
        except OSError:
            return []
        out = []
        for l in lines:
            try:
                out.append(json.loads(l))
            except ValueError:
                continue
        return out


hub = Hub()
audit = Audit()
