#!/usr/bin/env python3
# Sh!Va Network Automation Lab - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Sh!Va bounded runner: run a command with a hard time limit that cannot be
defeated by terminal job control, ignored signals or orphaned grandchildren.

Why: `netlab validate` uses `docker exec -it` whenever its stdin is a TTY. Under
`timeout` (which moves the command into a background process group) the kernel
then stops the whole group with SIGTTOU/SIGTTIN (state T, do_signal_stop), and
the stopped `timeout` can never fire. uutils `timeout` also sends its final KILL
only to the direct child, so TERM-ignoring grandchildren survive.

What this does:
  * starts the command in a NEW SESSION (setsid): no controlling terminal, so
    SIGTTOU/SIGTTIN job-control stops are impossible; pid == pgid == sid
  * stdin = /dev/null, so tools do not detect a TTY (netlab omits `-it`)
  * on timeout: SIGTERM + SIGCONT to the whole process group, grace period,
    then SIGKILL to the whole group (stopped processes included)
  * after a normal exit the group is swept with SIGKILL, so no orphans remain
  * SIGINT/SIGTERM/SIGHUP received by this runner are forwarded to the group
stdout/stderr are inherited, so callers can redirect output normally.

Usage: run_bounded.py <timeout_seconds> [--grace N] -- <command> [args...]
Exit:  command's exit code; 124 on timeout; 125 on runner error
       (negative signal deaths are reported as 128+signal, like a shell)
"""
import os
import signal
import subprocess
import sys
import time


def usage(msg):
    sys.stderr.write(f"run_bounded: {msg}\nusage: run_bounded.py <seconds> [--grace N] -- cmd [args]\n")
    sys.exit(125)


args = sys.argv[1:]
if "--" not in args:
    usage("missing '--' before the command")
sep = args.index("--")
opts, cmd = args[:sep], args[sep + 1:]
if not cmd or not opts:
    usage("missing timeout or command")
try:
    limit = float(opts[0])
    grace = float(opts[opts.index("--grace") + 1]) if "--grace" in opts else 5.0
except (ValueError, IndexError):
    usage("invalid timeout/grace value")
if limit <= 0:
    usage("timeout must be > 0")


def group_alive(pgid):
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def signal_group(pgid, sig):
    try:
        os.killpg(pgid, sig)
    except ProcessLookupError:
        pass


def terminate_group(pgid):
    """TERM (+CONT so stopped members can act on it), grace, then KILL."""
    signal_group(pgid, signal.SIGTERM)
    signal_group(pgid, signal.SIGCONT)
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline and group_alive(pgid):
        time.sleep(0.1)
    signal_group(pgid, signal.SIGKILL)


try:
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, start_new_session=True)
except OSError as e:
    usage(f"cannot start {cmd[0]}: {e}")
pgid = proc.pid  # start_new_session => the child is session + group leader


def forward(signum, _frame):
    terminate_group(pgid)
    sys.exit(128 + signum)


for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
    signal.signal(s, forward)

try:
    rc = proc.wait(timeout=limit)
    rc = 128 - rc if rc < 0 else rc
except subprocess.TimeoutExpired:
    sys.stderr.write(f"run_bounded: '{cmd[0]}' exceeded {limit:g}s - terminating its process group {pgid}\n")
    terminate_group(pgid)
    try:
        proc.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        pass
    rc = 124
finally:
    # sweep: kill any group member left behind (e.g. orphaned docker exec)
    if group_alive(pgid):
        signal_group(pgid, signal.SIGKILL)
sys.exit(rc)
