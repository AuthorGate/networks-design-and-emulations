# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""Backend unit tests. They never touch the lab: the collector loop and all
process execution are replaced, so they run with or without containers."""
import asyncio
import os
import tempfile

import pytest

os.environ["SHIVA_WEB_TOKEN"] = "unit-test-token-" + "x" * 32
os.environ["SHIVA_STATE_DIR"] = tempfile.mkdtemp(prefix="shiva-web-test-")

from fastapi.testclient import TestClient  # noqa: E402

from app import collector as collector_mod, config, devices, main, operations, results, runner, security, topology  # noqa: E402

TOKEN = os.environ["SHIVA_WEB_TOKEN"]


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    security._fails.clear()
    yield
    security._fails.clear()
AUTH = {"Authorization": f"Bearer {TOKEN}"}
calls: list[list[str]] = []


async def fake_run(argv, timeout=8, stdin_data=None, env=None):
    calls.append(list(argv))
    return runner.Result(1, "", "lab not available in unit tests", 0.0)


@pytest.fixture(scope="module")
def client():
    collector_mod.collector.start = lambda: collector_mod.collector.load_topology()  # no polling loop
    operations.ops.startup_recovery = lambda: asyncio.sleep(0)
    runner.run = fake_run
    collector_mod.run = fake_run
    with TestClient(main.app) as c:
        yield c


# ------------------------------------------------------------------ auth
def test_health_is_public(client):
    assert client.get("/api/health").json()["ok"] is True


@pytest.mark.parametrize("path", ["/api/state", "/api/topology", "/api/results/runs", "/api/ops", "/api/audit",
                                  "/api/devices/r1", "/api/export/runs.json"])
def test_read_endpoints_require_token(client, path):
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"Authorization": "Bearer wrong"}).status_code == 401


@pytest.mark.parametrize("path", ["/api/lab/start", "/api/lab/stop", "/api/lab/restart", "/api/ping/start", "/api/ping/stop",
                                  "/api/link/cut", "/api/link/restore", "/api/experiments/link", "/api/reset"])
def test_state_changing_endpoints_require_token(client, path):
    assert client.post(path, json={}).status_code == 401


def test_valid_token(client):
    assert client.post("/api/auth/check", headers=AUTH).json() == {"ok": True}


def test_failed_logins_rate_limited(client):
    security._fails.clear()
    codes = [client.post("/api/auth/check", headers={"Authorization": "Bearer bad"}).status_code for _ in range(12)]
    assert codes[:10] == [401] * 10 and 429 in codes[10:]
    security._fails.clear()


# ------------------------------------------------------------------ validation / allowlist
@pytest.mark.parametrize("path", ["/api/lab/rm-rf", "/api/lab/start;id", "/api/experiments/flood", "/api/experiments/link%20--capture"])
def test_unknown_operations_rejected(client, path):
    assert client.post(path, headers=AUTH, json={}).status_code in (404, 422)


@pytest.mark.parametrize("body", [{"mode": "shutdown"}, {"mode": "link; reboot"}, {"mode": "link", "iface": "eth0"}, {"cmd": "id"}])
def test_cut_body_validation(client, body):
    assert client.post("/api/link/cut", headers=AUTH, json=body).status_code == 422


@pytest.mark.parametrize("body", [{"interval_ms": 1}, {"interval_ms": 100000}, {"duration_s": 999999}, {"interval_ms": "100; id"},
                                  {"target": "8.8.8.8"}])
def test_ping_body_validation(client, body):
    assert client.post("/api/ping/start", headers=AUTH, json=body).status_code == 422


@pytest.mark.parametrize("node", ["r9", "eth0", "..", "r1;id", "clab-shiva-r1"])
def test_device_name_allowlist(client, node):
    assert client.get(f"/api/devices/{node}", headers=AUTH).status_code in (404, 422)


@pytest.mark.parametrize("run", ["../../etc", "20261127-131415-evil", "x" * 30])
def test_run_id_validation(client, run):
    assert client.get(f"/api/results/runs/{run}", headers=AUTH).status_code in (404, 422)


def test_safe_token_rejects_shell_metacharacters():
    for bad in ["eth2; reboot", "$(id)", "a b", "`x`", "eth2|x", "", "x" * 100]:
        with pytest.raises(runner.UnsafeValue):
            runner.safe_token(bad)
    assert runner.safe_token("172.16.1.0/24") == "172.16.1.0/24"


def test_vtysh_allowlist():
    with pytest.raises(runner.UnsafeValue):
        asyncio.run(runner.vtysh("r1", "configure terminal"))
    with pytest.raises(runner.UnsafeValue):
        asyncio.run(runner.vtysh("pc1", "show ip route"))


def test_container_allowlist():
    with pytest.raises(runner.UnsafeValue):
        runner.container("some-other-container")


def test_no_shell_true_anywhere():
    src = "".join(open(os.path.join(os.path.dirname(main.__file__), f)).read()
                  for f in os.listdir(os.path.dirname(main.__file__)) if f.endswith(".py"))
    assert "shell=True" not in src and "create_subprocess_shell" not in src and "os.system" not in src


def test_operations_refuse_when_lab_not_running(client):
    collector_mod.collector.state = {"lab": {"status": "STOPPED"}}
    r = client.post("/api/link/cut", headers=AUTH, json={"mode": "link"})
    assert r.status_code == 400 and "not RUNNING" in r.json()["detail"]
    assert client.post("/api/experiments/silent", headers=AUTH, json={}).status_code == 400
    assert client.post("/api/ping/start", headers=AUTH, json={}).status_code == 400


def test_conflicting_operation_returns_409(client):
    async def hold():
        await operations.ops.lock.acquire()
    asyncio.run(hold())
    operations.ops.current = {"name": "experiment-link", "started": 0}
    collector_mod.collector.state = {"lab": {"status": "RUNNING"}, "links": {"r2-r3": {"status": "up"}}}
    try:
        r = client.post("/api/link/cut", headers=AUTH, json={"mode": "link"})
        assert r.status_code == 409
        assert client.post("/api/lab/stop", headers=AUTH).status_code == 409
    finally:
        operations.ops.current = None
        operations.ops.lock.release()


def test_lifecycle_flock_conflict_detected():
    import fcntl
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    fd = os.open(config.LIFECYCLE_LOCK, os.O_WRONLY | os.O_CREAT)
    fcntl.flock(fd, fcntl.LOCK_EX)
    try:
        assert operations.lifecycle_lock_free() is False
        with pytest.raises(operations.Conflict):
            operations.LifecycleFlock("test").__enter__()
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)
    assert operations.lifecycle_lock_free() is True


# ------------------------------------------------------------------ network restrictions
def test_client_address_restriction():
    assert security.client_allowed("127.0.0.1")
    assert not security.client_allowed("8.8.8.8")
    assert not security.client_allowed("192.168.244.50")       # LAN only when explicitly allowed
    assert not security.client_allowed(None)


def test_host_header_restriction(client):
    assert client.get("/api/health", headers={"Host": "evil.example.com"}).status_code == 403
    assert client.get("/api/health", headers={"Host": "127.0.0.1:8088"}).status_code == 200


def test_security_headers(client):
    h = client.get("/api/health").headers
    assert h["X-Frame-Options"] == "DENY" and "frame-ancestors 'none'" in h["Content-Security-Policy"]
    assert h["X-Content-Type-Options"] == "nosniff"


def test_spa_path_traversal(client):
    r = client.get("/../../backend/app/security.py")
    assert "TOKEN" not in r.text


def test_websocket_requires_token(client):
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "token": "wrong"})
        assert ws.receive_json()["type"] == "auth_failed"


def test_websocket_hello_with_token(client):
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "token": TOKEN})
        hello = ws.receive_json()
        assert hello["type"] == "hello" and hello["topology"]["paths"]["primary"] == ["pc1", "r2", "r3", "pc2"]


def test_websocket_rejects_foreign_origin(client):
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers={"Origin": "http://evil.example.com"}) as ws:
            ws.receive_json()


# ------------------------------------------------------------------ data model / evidence
def test_topology_from_netlab_data():
    t = topology.build()
    assert {n["id"] for n in t["nodes"]} == {"r1", "r2", "r3", "pc1", "pc2"}
    assert {l["id"] for l in t["links"]} == {"r1-r2", "r1-r3", "r2-r3", "pc1-r2", "pc2-r3"}
    l = topology.link(t, "r2", "r3")
    assert (l["a"]["ifname"], l["a"]["ip"], l["b"]["ifname"], l["b"]["ip"]) == ("eth2", "10.1.0.9/30", "eth2", "10.1.0.10/30")
    assert t["paths"]["primary"] == ["pc1", "r2", "r3", "pc2"]
    assert t["paths"]["backup"] == ["pc1", "r2", "r1", "r3", "pc2"]
    assert t["ospf"] == {"area": "0.0.0.0", "hello": 1, "dead": 4}


def test_fib_path_walk():
    c = collector_mod.Collector()
    c.load_topology()
    nodes = {n: {"container": "running", "running": True} for n in config.NODES}
    nh = lambda gw, dev: {"gateway": gw, "dev": dev, "connected": False, "ecmp": None}  # noqa: E731
    conn = lambda dev: {"gateway": None, "dev": dev, "connected": True, "ecmp": None}  # noqa: E731
    st = {"nodes": nodes, "routers": {
        "r2": {"ok": True, "fib": {"pc2": nh("10.1.0.1", "eth1"), "pc1": conn("eth3")}},
        "r1": {"ok": True, "fib": {"pc2": nh("10.1.0.6", "eth2"), "pc1": nh("10.1.0.2", "eth1")}},
        "r3": {"ok": True, "fib": {"pc2": conn("eth3"), "pc1": nh("10.1.0.5", "eth1")}}}}
    assert c.fib_path(st, "pc1", "pc2")["nodes"] == ["pc1", "r2", "r1", "r3", "pc2"]
    st["routers"]["r2"]["fib"]["pc2"] = None
    p = c.fib_path(st, "pc1", "pc2")
    assert p["complete"] is False


def test_link_status_is_conservative():
    c = collector_mod.Collector()
    c.load_topology()
    up = {"admin": "UP", "oper": "UP", "netem": False, "lower_up": True}
    nodes = {n: {"container": "running", "running": True} for n in config.NODES}
    def rtr(nbrs, **ov):
        return {"ok": True, "ifaces": {"eth1": dict(up), "eth2": {**up, **ov}, "eth3": dict(up)}, "neighbors": nbrs,
                "fib": {"pc1": None, "pc2": None}}
    full = {"state": "Full/-"}
    st = {"lab": {"status": "RUNNING"}, "nodes": nodes, "hosts": {h: {"ok": True, "ifaces": {"eth1": dict(up)}} for h in config.HOSTS},
          "routers": {"r1": rtr({"10.0.0.2": full, "10.0.0.3": full}), "r2": rtr({"10.0.0.1": full, "10.0.0.3": full}),
                      "r3": rtr({"10.0.0.1": full, "10.0.0.2": full})}}
    c._derive(st)
    assert st["links"]["r2-r3"]["status"] == "up"
    # silent failure: interfaces up, netem present
    st["routers"]["r2"] = rtr({"10.0.0.1": full}, netem=True)
    c._derive(st)
    assert st["links"]["r2-r3"]["status"] == "degraded"
    # physical failure
    st["routers"]["r2"] = rtr({"10.0.0.1": full}, admin="DOWN", oper="DOWN")
    c._derive(st)
    assert st["links"]["r2-r3"]["status"] == "down"
    # no data -> unknown, never 'up'
    st["routers"]["r2"] = {"ok": False}
    c._derive(st)
    assert st["links"]["r2-r3"]["status"] == "unknown"


def test_results_parsing():
    runs = results.list_runs()
    assert runs and all(r["mode"] in ("link", "silent") for r in runs)
    d = results.run_detail(runs[-1]["run"])
    assert d["phases"]["during"]["path_nodes"][:2] == ["pc1", "r2"]
    q = results.qa()
    assert q["qa"]["rows"] and q["tests"]["total"] == 18


def test_running_config_sanitised():
    cfg = "hostname r1\n password zebra\n ip ospf authentication-key SECRET\nsnmp-server community public\n"
    out = devices.sanitize_config(cfg)
    assert "zebra" not in out and "SECRET" not in out and "public" not in out and "hostname r1" in out


def test_exports(client):
    r = client.get("/api/export/runs.csv", headers=AUTH)
    assert r.status_code == 200 and r.text.startswith("run,mode")
    assert "attachment" in r.headers["content-disposition"]
    r = client.get("/api/export/../../etc/passwd.json", headers=AUTH)
    assert "root:" not in r.text


def test_audit_log_written(client):
    client.post("/api/auth/check", headers=AUTH)
    assert any(r["action"] == "auth:login" for r in main.audit.tail(50))
    assert oct(os.stat(config.AUDIT_LOG).st_mode & 0o777) == "0o600"
