# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Allowlisted state-changing operations.

  * lab-start / lab-stop / lab-restart -> the project's scripts/start.sh, stop.sh,
    restart.sh (they take the shared lifecycle flock themselves)
  * experiment-link / experiment-silent -> scripts/failover.sh (unchanged)
  * link-cut / link-restore / reset     -> the same mechanisms failover.sh uses
    ('ip link set <if> down' on R2, or tc netem 100% loss on both ends), applied
    to the R2-R3 link only, with interface names from the netlab data model.

Concurrency: one exclusive operation at a time (HTTP 409 otherwise). Lab-mutating
operations also take the project's shared lifecycle flock (non-blocking) so
that a CLI start/stop/restart cannot run in the middle of them, and they refuse
to run while a CLI lifecycle operation holds it.

Safety: a manual cut is persisted in link-state.json (outside the project);
if the backend stops or crashes while the link is cut, the next start restores
it automatically (SHIVA_WEB_AUTO_RESTORE=1, default) and shutdown restores it too.
"""
from __future__ import annotations

import asyncio
import fcntl
import json
import os
import re
import time
from typing import Any, Optional

from . import config, topology
from .collector import collector, fmt_nh
from .hub import audit, hub
from .ping import ping
from .runner import Streamer, dexec, project_env, safe_token


class Conflict(RuntimeError):
    pass


class OpError(RuntimeError):
    pass


class LifecycleFlock:
    """Non-blocking hold of the project's shared lifecycle lock (scripts/lib.sh)."""

    def __init__(self, who: str):
        self.who, self.fd = who, None

    def __enter__(self):
        config.STATE_DIR.mkdir(parents=True, exist_ok=True)
        self.fd = os.open(config.LIFECYCLE_LOCK, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_CLOEXEC, 0o644)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(self.fd)
            self.fd = None
            try:
                owner = config.LIFECYCLE_OWNER.read_text().strip()
            except OSError:
                owner = "unknown"
            if f"pid={os.getpid()}" in owner:      # stale entry of ours: the holder did not record itself
                owner = "held by another process"
            raise Conflict(f"a lab lifecycle operation is running ({owner}); try again when it has finished")
        if self.who == "probe":
            return self
        try:
            config.LIFECYCLE_OWNER.write_text(f"web-dashboard:{self.who} pid={os.getpid()} since "
                                              f"{time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        except OSError:
            pass
        return self

    def __exit__(self, *exc):
        if self.fd is not None:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
            os.close(self.fd)
            self.fd = None


def lifecycle_lock_free() -> bool:
    try:
        with LifecycleFlock("probe"):
            return True
    except Conflict:
        return False


class Measurement:
    """Timestamps of one manual cut/restore cycle (all host clock, epoch seconds)."""

    def __init__(self, mode: str):
        self.mode = mode
        self.t: dict[str, Optional[float]] = {k: None for k in (
            "cut", "nbr_down", "fib_alt", "restore", "nbr_full", "fib_direct")}
        self.samples = 0
        self.poll_ms: list[float] = []

    def mark(self, key: str, ts: float) -> bool:
        if self.t.get(key) is None:
            self.t[key] = ts
            return True
        return False

    def summary(self) -> dict:
        t = self.t

        def d(a, b):
            return round((t[b] - t[a]) * 1000, 1) if t.get(a) and t.get(b) else None

        outage = None
        fwd_recovery = None
        if t["cut"]:
            wins = [o for o in ping.outages if o["start"] >= t["cut"] - 0.5 and not o.get("open")]
            if wins:
                outage = wins[0]
                fwd_recovery = round((wins[0]["end"] - t["cut"]) * 1000, 1)
            elif ping.started and ping.started < t["cut"] and ping._in_loss and ping._in_loss >= t["cut"] - 0.5:
                outage = {"start": ping._in_loss, "end": None, "open": True, "lost": ping._loss_count}
        avg_poll = round(sum(self.poll_ms) / len(self.poll_ms), 1) if self.poll_ms else None
        return {
            "mode": self.mode, "timestamps": t,
            "ospf_detection_ms": d("cut", "nbr_down"),
            "routing_convergence_ms": d("cut", "fib_alt"),
            "forwarding_recovery_ms": fwd_recovery,
            "connectivity_outage": outage,
            "adjacency_restore_ms": d("restore", "nbr_full"),
            "route_return_ms": d("restore", "fib_direct"),
            "monitor_resolution_ms": avg_poll,
            "ping_running": ping.running,
            "note": "Measured by polling R2 inside the container (resolution = monitor_resolution_ms); "
                    "outage measured by tools/icmp_probe.py (resolution = probe interval). "
                    "Start continuous ping BEFORE cutting the link to measure the outage.",
        }


class Operations:
    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.current: Optional[dict] = None
        self.last: Optional[dict] = None
        self.streamer: Optional[Streamer] = None
        self.link_state: dict = self._load_link_state()
        self.measure: Optional[Measurement] = None
        self.last_measure: Optional[dict] = None
        self.monitor_task: Optional[asyncio.Task] = None
        self.experiment_result: Optional[dict] = None
        self.history: list[dict] = []

    # ------------------------------------------------------------- persistence
    def _load_link_state(self) -> dict:
        try:
            return json.loads(config.LINK_STATE_FILE.read_text())
        except (OSError, ValueError):
            return {"cut": False}

    def _save_link_state(self, **kw) -> None:
        self.link_state = {**kw, "updated": time.time()}
        try:
            config.WEB_STATE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = config.LINK_STATE_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.link_state))
            os.replace(tmp, config.LINK_STATE_FILE)
        except OSError:
            pass

    # ------------------------------------------------------------- helpers
    def status(self) -> dict:
        return {"current": self.current, "last": self.last, "link_state": self.link_state,
                "measurement": self.measure.summary() if self.measure else self.last_measure,
                "experiment_result": self.experiment_result, "ping": ping.stats(),
                "lifecycle_lock_free": lifecycle_lock_free() if not self.current else None}

    def _publish(self) -> None:
        hub.publish({"type": "ops", "ops": self.status()})

    def _test_link(self) -> tuple[dict, dict, dict]:
        topo = collector.topo or topology.static()
        l = topology.link(topo, *config.TEST_LINK)
        a, b = topology.end_of(l, config.TEST_LINK[0]), topology.end_of(l, config.TEST_LINK[1])
        for e in (a, b):
            if not config.IFNAME_RE.match(e["ifname"]):        # never eth0 / mgmt
                raise OpError(f"refusing to touch interface {e['ifname']}")
        return l, a, b

    def _require_running(self) -> None:
        if collector.state.get("lab", {}).get("status") != "RUNNING":
            raise OpError("the lab is not RUNNING (5/5) according to the latest backend poll")

    async def _begin(self, name: str, client: str, params: Any = None) -> None:
        if self.lock.locked():
            raise Conflict(f"operation '{self.current['name'] if self.current else '?'}' is already running")
        await self.lock.acquire()
        self.current = {"name": name, "started": time.time(), "client": client, "params": params}
        audit.write(f"op:{name}:start", client=client, detail=params)
        hub.event("op_start", f"Operation started: {name}", severity="info", data={"op": name}, source="operation")
        self._publish()

    def _end(self, name: str, client: str, ok: bool, message: str, data: Any = None) -> dict:
        res = {"name": name, "ok": ok, "message": message, "finished": time.time(),
               "started": self.current["started"] if self.current else None, "data": data}
        self.last = res
        self.history.append(res)
        del self.history[:-50]
        self.current = None
        if self.lock.locked():
            self.lock.release()
        audit.write(f"op:{name}:end", client=client, ok=ok, detail=message)
        hub.event("op_end", f"Operation {name}: {'completed' if ok else 'FAILED'} - {message}",
                  severity="ok" if ok else "error", data={"op": name, "ok": ok}, source="operation")
        self._publish()
        collector.poke()
        return res

    # ------------------------------------------------------------- lifecycle
    async def lifecycle(self, op: str, client: str) -> dict:
        script = {"lab-start": "start.sh", "lab-stop": "stop.sh", "lab-restart": "restart.sh"}[op]
        timeout = {"lab-start": config.T_START, "lab-stop": config.T_STOP, "lab-restart": config.T_RESTART}[op]
        await self._begin(op, client)
        asyncio.create_task(self._run_lifecycle(op, script, timeout, client))
        return {"accepted": True, "op": op}

    async def _run_lifecycle(self, op: str, script: str, timeout: int, client: str) -> None:
        ok, msg = False, ""
        try:
            if op in ("lab-stop", "lab-restart"):
                if ping.running:
                    await ping.stop()
                await self._stop_monitor()
                if op == "lab-stop":
                    collector.paused_reason = "lab teardown in progress"
            streamer = Streamer([str(config.SCRIPTS_DIR / script)], timeout,
                                lambda line: self._oplog(op, line), env=project_env(), cwd=str(config.PROJECT_DIR))
            self.streamer = streamer
            r = await streamer.run()
            ok = r.rc == 0
            msg = {0: "completed successfully", 3: "BLOCKED (missing permission or dependency)",
                   124: f"timed out after {timeout}s"}.get(r.rc, f"exit code {r.rc}")
            if ok and op in ("lab-stop", "lab-restart"):
                self._save_link_state(cut=False)     # a redeployed lab always has all links up
        except Exception as e:
            msg = f"error: {e}"
        finally:
            self.streamer = None
            collector.paused_reason = None
            self._end(op, client, ok, msg)

    async def _oplog(self, op: str, line: str) -> None:
        hub.log_line(op, line)

    # ------------------------------------------------------------- ping
    async def ping_start(self, interval: float, duration: int, client: str) -> dict:
        self._require_running()
        audit.write("ping:start", client=client, detail={"interval": interval, "duration": duration})
        try:
            s = await ping.start(interval, duration)
        except RuntimeError as e:
            raise Conflict(str(e))
        self._publish()
        return s

    async def ping_stop(self, client: str) -> dict:
        audit.write("ping:stop", client=client)
        s = await ping.stop()
        self._publish()
        return s

    # ------------------------------------------------------------- link cut / restore
    async def _apply_cut(self, mode: str) -> None:
        _, a, b = self._test_link()
        if mode == "link":
            r = await dexec(a["node"], ["ip", "link", "set", safe_token(a["ifname"]), "down"])
            if not r.ok:
                raise OpError(f"ip link set down failed: {r.err.strip()[:200]}")
        else:
            for e in (a, b):
                r = await dexec(e["node"], ["tc", "qdisc", "replace", "dev", safe_token(e["ifname"]), "root",
                                            "netem", "loss", "100%"])
                if not r.ok:
                    raise OpError(f"tc netem on {e['node']} failed: {r.err.strip()[:200]}")

    async def _apply_restore(self) -> list[str]:
        """Undo BOTH failure mechanisms (idempotent)."""
        _, a, b = self._test_link()
        notes = []
        r = await dexec(a["node"], ["ip", "link", "set", safe_token(a["ifname"]), "up"])
        notes.append(f"{a['node']} {a['ifname']} link up: {'ok' if r.ok else r.err.strip()[:120]}")
        for e in (a, b):
            q = await dexec(e["node"], ["tc", "-j", "qdisc", "show", "dev", safe_token(e["ifname"])])
            if q.ok and '"netem"' in q.out:
                r = await dexec(e["node"], ["tc", "qdisc", "del", "dev", safe_token(e["ifname"]), "root"])
                notes.append(f"{e['node']} {e['ifname']} netem removed: {'ok' if r.ok else r.err.strip()[:120]}")
        return notes

    async def link_cut(self, mode: str, client: str) -> dict:
        self._require_running()
        if self.link_state.get("cut"):
            raise Conflict("the R2-R3 link is already cut - restore it first")
        st = collector.state
        if st.get("links", {}).get("-".join(sorted(config.TEST_LINK)), {}).get("status") != "up":
            raise OpError("the R2-R3 link is not confirmed UP by the latest poll - use Reset first")
        await self._begin("link-cut", client, {"mode": mode})
        try:
            flock = LifecycleFlock("link-cut").__enter__()
        except Conflict as e:
            self._end("link-cut", client, False, str(e))
            raise
        try:
            try:
                await self._stop_monitor()
                self.measure = Measurement(mode)
                self._save_link_state(cut=True, mode=mode, since=time.time(), by="web-dashboard")
                t = time.time()
                await self._apply_cut(mode)
                self.measure.mark("cut", t)
                what = ("'ip link set eth down' on R2 (carrier loss)" if mode == "link"
                        else "tc netem 100% loss on both ends (interfaces stay UP)")
                hub.event("link_cut", f"R2-R3 link cut by operator: {what}", ts=t, severity="error",
                          data={"mode": mode}, source="operation")
                self.monitor_task = asyncio.create_task(self._monitor("cut", 30))
            finally:
                flock.__exit__()
            collector.poke()
            return self._end("link-cut", client, True, f"R2-R3 link cut ({mode}); monitoring convergence")
        except OpError as e:
            await self._apply_restore()
            self._save_link_state(cut=False)
            self._end("link-cut", client, False, str(e))
            raise
        except Exception as e:
            await self._apply_restore()
            self._save_link_state(cut=False)
            self._end("link-cut", client, False, f"error: {e}")
            raise OpError(str(e))

    async def link_restore(self, client: str, op_name: str = "link-restore") -> dict:
        await self._begin(op_name, client)
        try:
            with LifecycleFlock(op_name):
                await self._stop_monitor()
                if not self.measure:
                    self.measure = Measurement(self.link_state.get("mode") or "unknown")
                t = time.time()
                notes = await self._apply_restore()
                self.measure.mark("restore", t)
                self._save_link_state(cut=False)
                hub.event("link_restore", "R2-R3 link restored by operator: " + "; ".join(notes), ts=t,
                          severity="ok", source="operation")
            verified = await self._monitor("restore", 30)
            collector.poke()
            msg = ("restored and VERIFIED: OSPF Full and R2 FIB back on the direct R2-R3 link" if verified
                   else "restore commands applied, but recovery was NOT confirmed within 30 s")
            return self._end(op_name, client, verified, msg, self.measure.summary())
        except Conflict as e:
            self._end(op_name, client, False, str(e))
            raise
        except Exception as e:
            self._end(op_name, client, False, f"error: {e}")
            raise OpError(str(e))
        finally:
            if self.measure:
                self.last_measure = self.measure.summary()

    async def _stop_monitor(self) -> None:
        if self.monitor_task and not self.monitor_task.done():
            self.monitor_task.cancel()
            try:
                await self.monitor_task
            except (asyncio.CancelledError, Exception):
                pass
        self.monitor_task = None

    async def _monitor(self, phase: str, duration: int) -> bool:
        """High-rate observation of R2 (inside the container): OSPF state of the R3
        neighbour and the FIB next hop to the PC2 LAN. Returns True when the
        expected end state of the phase was observed."""
        topo = collector.topo or topology.static()
        _, a, b = self._test_link()
        r3rid = safe_token(topology.node(topo, b["node"])["router_id"])
        lan = safe_token(topology.lan_of(topo, "pc2"))
        ifn = safe_token(a["ifname"])
        script = (f"end=$(( $(date +%s) + {int(duration)} )); while [ $(date +%s) -lt $end ]; do "
                  f"r=$(ip -o route show {lan} | head -1); "
                  f"n=$(timeout 2 vtysh -c 'show ip ospf neighbor' | awk '$1==\"{r3rid}\" {{print $3}}' | head -1); "
                  f"o=$(cat /sys/class/net/{ifn}/operstate); echo \"S|$r|$n|$o\"; sleep 0.05; done")
        proc = await asyncio.create_subprocess_exec(
            "docker", "exec", f"{config.CLAB_PREFIX}-{a['node']}", "sh", "-c", script,
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            start_new_session=True)
        m = self.measure
        done = False
        last_t = None
        try:
            assert proc.stdout
            while True:
                line = await asyncio.wait_for(proc.stdout.readline(), duration + 5)
                if not line:
                    break
                t = time.time()
                parts = line.decode(errors="replace").rstrip("\n").split("|")
                if len(parts) != 4 or not m:
                    continue
                _, route, nbr, oper = parts
                m.samples += 1
                if last_t:
                    m.poll_ms.append((t - last_t) * 1000)
                last_t = t
                direct = f"dev {ifn}" in route
                full = nbr.startswith("Full")
                if phase == "cut":
                    if not full and m.mark("nbr_down", t):
                        hub.event("measure_nbr_down", f"R2 lost OSPF adjacency with R3 (state now "
                                  f"'{nbr or 'absent'}') - {(t - m.t['cut']) * 1000:.0f} ms after the cut",
                                  node="r2", ts=t, severity="error")
                    if route and not direct and m.mark("fib_alt", t):
                        hub.event("measure_fib_alt", f"R2 FIB to {lan} switched to '{route.split(' proto')[0]}' - "
                                  f"{(t - m.t['cut']) * 1000:.0f} ms after the cut", node="r2", ts=t, severity="warn")
                    if m.t["nbr_down"] and m.t["fib_alt"]:
                        done = True
                        if t - m.t["cut"] > 6:
                            break
                else:
                    if full and m.mark("nbr_full", t):
                        hub.event("measure_nbr_full", f"R2-R3 OSPF adjacency FULL again - "
                                  f"{(t - m.t['restore']) * 1000:.0f} ms after restore", node="r2", ts=t, severity="ok")
                    if direct and m.mark("fib_direct", t):
                        hub.event("measure_fib_direct", f"R2 FIB to {lan} back on the direct link "
                                  f"'{route.split(' proto')[0]}' - {(t - m.t['restore']) * 1000:.0f} ms after restore",
                                  node="r2", ts=t, severity="ok")
                    if m.t["nbr_full"] and m.t["fib_direct"]:
                        done = True
                        break
                hub.publish({"type": "measurement", "measurement": m.summary()})
        except asyncio.TimeoutError:
            pass
        finally:
            if proc.returncode is None:
                try:
                    os.killpg(proc.pid, 9)
                except (ProcessLookupError, PermissionError):
                    pass
                # the in-container loop ends on its own at 'end'; make sure it does now
                await dexec(a["node"], ["pkill", "-f", f"/sys/class/net/{ifn}/operstate"], 4)
            if m:
                hub.publish({"type": "measurement", "measurement": m.summary()})
                self._publish()
        return done

    # ------------------------------------------------------------- experiments
    async def experiment(self, mode: str, capture: bool, client: str) -> dict:
        self._require_running()
        if self.link_state.get("cut"):
            raise Conflict("the R2-R3 link is manually cut - restore it before running an experiment")
        if not self.lock.locked() and not lifecycle_lock_free():
            raise Conflict("a lab lifecycle operation (start/stop/restart) is running; try again when it has finished")
        await self._begin(f"experiment-{mode}", client, {"mode": mode, "capture": capture})
        asyncio.create_task(self._run_experiment(mode, capture, client))
        return {"accepted": True, "op": f"experiment-{mode}"}

    async def _run_experiment(self, mode: str, capture: bool, client: str) -> None:
        op = f"experiment-{mode}"
        ok, msg, out_dir = False, "", None
        flock = LifecycleFlock(op)
        try:
            flock.__enter__()
        except Conflict as e:
            self._end(op, client, False, str(e))
            return
        try:
            self._save_link_state(cut=False, experiment={"mode": mode, "since": time.time(), "pid": None})
            argv = [str(config.SCRIPTS_DIR / "failover.sh"), "--mode", mode] + (["--capture"] if capture else [])
            out_re = re.compile(r"results in (results/failover/\d{8}-\d{6}-(?:link|silent))")

            async def on_line(line: str) -> None:
                nonlocal out_dir
                hub.log_line(op, line)
                mm = out_re.search(line)
                if mm:
                    out_dir = mm.group(1)
                ev = re.search(r"event: (\w+)", line)
                if ev:
                    hub.event(f"exp_{ev.group(1)}", f"failover.sh event: {ev.group(1)}", severity="info",
                              source="experiment", data={"mode": mode})

            self.streamer = Streamer(argv, config.T_EXPERIMENT, on_line, env=project_env(), cwd=str(config.PROJECT_DIR))
            r = await self.streamer.run()
            ok = r.rc == 0 and not self.streamer.cancelled
            msg = ("completed" if ok else ("cancelled by reset" if self.streamer.cancelled
                                           else f"failover.sh exit code {r.rc}"))
            if out_dir:
                from . import results
                self.experiment_result = results.run_detail(out_dir.split("/")[-1])
        except Exception as e:
            msg = f"error: {e}"
        finally:
            self.streamer = None
            # failover.sh restores the link in its trap; verify and enforce it anyway
            try:
                notes = await self._apply_restore()
                hub.log_line(op, "[web] post-experiment link check: " + "; ".join(notes))
            except Exception as e:
                hub.log_line(op, f"[web] post-experiment link check failed: {e}")
            self._save_link_state(cut=False)
            flock.__exit__()
            self._end(op, client, ok, msg, {"results_dir": out_dir})

    # ------------------------------------------------------------- reset
    async def reset(self, client: str) -> dict:
        cur = self.current
        if cur and cur["name"].startswith("experiment-") and self.streamer:
            hub.event("reset_cancel", "Reset requested: cancelling the running experiment (failover.sh cleanup "
                      "trap restores the link)", severity="warn", source="operation")
            audit.write("op:reset:cancel-experiment", client=client)
            await self.streamer.cancel(grace=25)
            for _ in range(60):
                if not self.lock.locked():
                    break
                await asyncio.sleep(0.5)
        elif cur:
            raise Conflict(f"operation '{cur['name']}' is running and cannot be interrupted safely")
        if ping.running:
            await ping.stop()
        res = await self.link_restore(client, op_name="reset")
        self.measure = None
        self._publish()
        return res

    # ------------------------------------------------------------- recovery
    async def startup_recovery(self) -> None:
        """Restore a link left cut by an interrupted dashboard session/experiment."""
        ls = self.link_state
        if not (ls.get("cut") or ls.get("experiment")):
            return
        hub.event("recovery_check", f"Previous session left state {ls} - checking the R2-R3 link", severity="warn",
                  source="operation")
        if not config.AUTO_RESTORE:
            return
        # wait for a REAL poll result (the initial placeholder state proves nothing)
        for attempt in range(60):
            status = collector.state.get("lab", {}).get("status") if collector.state.get("ts") else None
            if status == "RUNNING":
                break
            if status == "STOPPED":           # a redeploy always starts with every link up
                self._save_link_state(cut=False)
                return
            await asyncio.sleep(2)
        else:
            hub.event("recovery_pending", "Automatic recovery could not confirm the lab state - use Reset Experiment",
                      severity="warn", source="operation")
            return
        try:
            notes = await self._apply_restore()
            self._save_link_state(cut=False)
            audit.write("auto-restore", client="backend", ok=True, detail=notes)
            hub.event("auto_restore", "Automatic recovery: R2-R3 link restored after an interrupted session: "
                      + "; ".join(notes), severity="ok", source="operation")
        except Exception as e:
            audit.write("auto-restore", client="backend", ok=False, detail=str(e))

    async def shutdown(self) -> None:
        if self.streamer and self.current and self.current["name"].startswith("experiment-"):
            await self.streamer.cancel(grace=25)
        if ping.running:
            await ping.stop()
        await self._stop_monitor()
        if self.link_state.get("cut") and config.AUTO_RESTORE:
            try:
                await self._apply_restore()
                self._save_link_state(cut=False)
                audit.write("shutdown-restore", client="backend", ok=True)
            except Exception as e:
                audit.write("shutdown-restore", client="backend", ok=False, detail=str(e))


ops = Operations()
