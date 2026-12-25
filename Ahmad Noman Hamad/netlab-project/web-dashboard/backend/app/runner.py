# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Bounded, shell-free process execution.

Security model:
  * The host never runs a shell: every command is an argv list passed to
    create_subprocess_exec; no host shell is ever spawned by the backend.
  * Commands are built ONLY inside this backend from allowlisted templates.
    Values interpolated into in-container `sh -c` templates (interface names,
    prefixes, IPs) come from the netlab data model and must match strict regexes
    (safe_token) - request data is never interpolated.
  * Every process runs in its own session with stdin=/dev/null and a hard
    timeout; on timeout the whole process group is killed.
"""
from __future__ import annotations

import asyncio
import os
import re
import signal
import time
from dataclasses import dataclass
from typing import Awaitable, Callable, Optional, Sequence

from . import config

_SAFE = re.compile(r"^[A-Za-z0-9./:_-]{1,64}$")


class UnsafeValue(ValueError):
    pass


def safe_token(value: str) -> str:
    """Allow only characters that are inert inside a POSIX shell word."""
    if not isinstance(value, str) or not _SAFE.match(value):
        raise UnsafeValue(f"refusing unsafe value {value!r}")
    return value


@dataclass
class Result:
    rc: int
    out: str
    err: str
    duration: float
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.rc == 0 and not self.timed_out


def _kill_group(proc: asyncio.subprocess.Process, sig: int = signal.SIGKILL) -> None:
    try:
        os.killpg(proc.pid, sig)
    except (ProcessLookupError, PermissionError):
        pass


async def run(argv: Sequence[str], timeout: float = config.T_EXEC, stdin_data: Optional[bytes] = None,
              env: Optional[dict] = None) -> Result:
    t0 = time.monotonic()
    try:
        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdin=asyncio.subprocess.PIPE if stdin_data is not None else asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            start_new_session=True, env=env)
    except OSError as e:
        return Result(127, "", str(e), 0.0)
    try:
        out, err = await asyncio.wait_for(proc.communicate(stdin_data), timeout)
        return Result(proc.returncode if proc.returncode is not None else -1,
                      out.decode(errors="replace"), err.decode(errors="replace"), time.monotonic() - t0)
    except asyncio.TimeoutError:
        _kill_group(proc)
        try:
            await asyncio.wait_for(proc.wait(), 3)
        except asyncio.TimeoutError:
            pass
        return Result(124, "", f"timed out after {timeout}s", time.monotonic() - t0, timed_out=True)
    except asyncio.CancelledError:
        _kill_group(proc)
        raise


def container(node: str) -> str:
    if node not in config.NODES:
        raise UnsafeValue(f"unknown node {node!r}")
    return f"{config.CLAB_PREFIX}-{node}"


async def dexec(node: str, argv: Sequence[str], timeout: float = config.T_EXEC,
                stdin_data: Optional[bytes] = None) -> Result:
    """docker exec into a lab container (node validated against the allowlist)."""
    pre = ["docker", "exec"] + (["-i"] if stdin_data is not None else []) + [container(node)]
    return await run(pre + list(argv), timeout, stdin_data)


async def vtysh(router: str, command: str, timeout: float = config.T_EXEC) -> Result:
    if router not in config.ROUTERS:
        raise UnsafeValue(f"{router!r} is not a router")
    if command not in VTYSH_ALLOWED:
        raise UnsafeValue(f"vtysh command not allowlisted: {command!r}")
    # 'timeout' inside the container ends vtysh even if the docker client is killed
    return await dexec(router, ["timeout", str(int(timeout)), "vtysh", "-c", command], timeout + 2)


VTYSH_ALLOWED = frozenset({
    "show ip ospf json",
    "show ip ospf neighbor json",
    "show ip ospf interface json",
    "show ip route json",
    "show ip route",
    "show ip ospf neighbor",
    "show running-config",
    "show ip ospf database",
})


class Streamer:
    """Run a long project script, streaming stdout lines to a callback.
    The child gets its own session; cancel() sends SIGTERM to the leader only
    (so bash cleanup traps can run), then escalates to the group."""

    def __init__(self, argv: Sequence[str], timeout: float, on_line: Callable[[str], Awaitable[None]],
                 env: Optional[dict] = None, cwd: Optional[str] = None):
        self.argv, self.timeout, self.on_line, self.env, self.cwd = list(argv), timeout, on_line, env, cwd
        self.proc: Optional[asyncio.subprocess.Process] = None
        self.cancelled = False

    async def run(self) -> Result:
        t0 = time.monotonic()
        self.proc = await asyncio.create_subprocess_exec(
            *self.argv, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT, start_new_session=True, env=self.env, cwd=self.cwd)
        tail: list[str] = []

        async def pump():
            assert self.proc and self.proc.stdout
            while True:
                line = await self.proc.stdout.readline()
                if not line:
                    break
                s = _strip_ansi(line.decode(errors="replace").rstrip("\n"))
                tail.append(s)
                del tail[:-400]
                await self.on_line(s)

        timed_out = False
        try:
            await asyncio.wait_for(asyncio.gather(pump(), self.proc.wait()), self.timeout)
        except asyncio.TimeoutError:
            timed_out = True
            await self.cancel(grace=10)
        rc = self.proc.returncode if self.proc.returncode is not None else -1
        return Result(124 if timed_out else rc, "\n".join(tail), "", time.monotonic() - t0, timed_out)

    async def cancel(self, grace: float = 20) -> None:
        self.cancelled = True
        p = self.proc
        if not p or p.returncode is not None:
            return
        try:
            p.send_signal(signal.SIGTERM)     # leader only -> its EXIT/TERM trap restores the link
        except ProcessLookupError:
            return
        # bash runs a trap only after the current foreground command returns:
        # end the script's own 'sleep' children so the trap runs immediately
        deadline = time.monotonic() + grace
        while p.returncode is None and time.monotonic() < deadline:
            _term_sleep_children(p.pid)
            try:
                await asyncio.wait_for(p.wait(), 0.5)
            except asyncio.TimeoutError:
                pass
        if p.returncode is None:
            _kill_group(p)
        # sweep leftovers of the group
        _kill_group(p)


def _term_sleep_children(pid: int) -> None:
    try:
        kids = open(f"/proc/{pid}/task/{pid}/children").read().split()
    except OSError:
        return
    for k in kids:
        try:
            if open(f"/proc/{k}/comm").read().strip() == "sleep":
                os.kill(int(k), signal.SIGTERM)
        except (OSError, ValueError):
            pass


_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def _strip_ansi(s: str) -> str:
    return _ANSI.sub("", s)


def project_env() -> dict:
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "USER", "LANG", "LC_ALL", "XDG_STATE_HOME",
                                                          "SHIVA_STATE_DIR", "DOCKER_HOST", "TMPDIR")}
    env["NO_COLOR"] = "1"
    env["TERM"] = "dumb"
    return env
