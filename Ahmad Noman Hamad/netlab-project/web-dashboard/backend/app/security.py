# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Authentication and access restriction.

  * A random 256-bit access token is generated on first start and stored with
    mode 0600 in ~/.local/state/shiva-netlab/web-dashboard/access-token
    (outside the project directory, never served, never logged).
  * Every /api endpoint except /api/health requires `Authorization: Bearer
    <token>`; the WebSocket requires the token in its first message.
    Bearer tokens are not sent automatically by browsers, so CSRF is not possible.
  * Client address allowlist: loopback always; additional CIDRs only when
    configured (SHIVA_WEB_ALLOWED_NETS) for the optional LAN binding.
  * Host-header allowlist blocks DNS-rebinding attacks.
  * Failed logins are rate limited per client address.
"""
from __future__ import annotations

import hmac
import ipaddress
import os
import secrets
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from . import config


def load_or_create_token() -> str:
    env = os.environ.get("SHIVA_WEB_TOKEN")
    if env:
        return env
    config.WEB_STATE_DIR.mkdir(parents=True, exist_ok=True)
    os.chmod(config.WEB_STATE_DIR, 0o700)
    try:
        tok = config.TOKEN_FILE.read_text().strip()
        if len(tok) >= 32:
            os.chmod(config.TOKEN_FILE, 0o600)
            return tok
    except OSError:
        pass
    tok = secrets.token_urlsafe(32)
    fd = os.open(config.TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(tok + "\n")
    return tok


TOKEN = load_or_create_token()

_nets = [ipaddress.ip_network("127.0.0.0/8"), ipaddress.ip_network("::1/128")]
for c in config.ALLOWED_CLIENT_NETS:
    try:
        _nets.append(ipaddress.ip_network(c, strict=False))
    except ValueError:
        pass


def client_allowed(host: str | None) -> bool:
    if not host:
        return False
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return host == "testclient"            # FastAPI TestClient in the unit tests
    return any(ip in n for n in _nets)


def allowed_hosts() -> set[str]:
    hosts = {"127.0.0.1", "localhost", "[::1]"}
    if config.BIND_HOST not in ("127.0.0.1", "0.0.0.0", "::"):
        hosts.add(config.BIND_HOST)
    for h in os.environ.get("SHIVA_WEB_EXTRA_HOSTS", "").split(","):
        if h.strip():
            hosts.add(h.strip())
    hosts.add("testserver")
    return hosts


def host_allowed(host_header: str | None) -> bool:
    if not host_header:
        return False
    h = host_header.rsplit(":", 1)[0] if not host_header.startswith("[") else host_header.split("]")[0] + "]"
    return h in allowed_hosts()


_fails: dict[str, deque] = defaultdict(lambda: deque(maxlen=20))


def check_token(candidate: str | None, client: str) -> bool:
    now = time.time()
    q = _fails[client]
    recent = [t for t in q if now - t < 60]
    if len(recent) >= 10:
        raise HTTPException(429, "too many failed authentication attempts - wait one minute")
    ok = bool(candidate) and hmac.compare_digest(candidate.encode(), TOKEN.encode())
    if not ok and candidate:          # only attempts that present a token count
        q.append(now)
    return ok


def require_auth(request: Request) -> str:
    client = request.client.host if request.client else "-"
    auth = request.headers.get("authorization", "")
    tok = auth[7:].strip() if auth.lower().startswith("bearer ") else None
    if not check_token(tok, client):
        raise HTTPException(401, "authentication required", headers={"WWW-Authenticate": "Bearer"})
    return client
