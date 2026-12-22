# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""FastAPI application: REST API + WebSocket + built frontend (single origin)."""
from __future__ import annotations

import asyncio
import contextlib
import json
import time
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Path, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from . import config, devices, results, security, topology
from .collector import collector
from .hub import audit, hub
from .operations import Conflict, OpError, ops
from .ping import ping
from .runner import UnsafeValue

VERSION = "1.0.0"


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    audit.write("backend:start", client="backend", detail={"bind": f"{config.BIND_HOST}:{config.BIND_PORT}",
                                                            "version": VERSION})
    collector.start()
    asyncio.create_task(ops.startup_recovery())
    yield
    await ops.shutdown()
    await collector.stop()
    audit.write("backend:stop", client="backend")


app = FastAPI(title="Sh!Va Interactive Network Dashboard API", version=VERSION, lifespan=lifespan,
              docs_url=None, redoc_url=None, openapi_url=None)


# ---------------------------------------------------------------- middleware
@app.middleware("http")
async def guard(request: Request, call_next):
    client = request.client.host if request.client else None
    if not security.client_allowed(client):
        return PlainTextResponse("forbidden: client address not allowed", status_code=403)
    if not security.host_allowed(request.headers.get("host")):
        return PlainTextResponse("forbidden: unexpected Host header", status_code=403)
    resp: Response = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
    if request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.exception_handler(Conflict)
async def _conflict(_: Request, e: Conflict):
    return JSONResponse({"detail": str(e)}, status_code=409)


@app.exception_handler(OpError)
async def _operr(_: Request, e: OpError):
    return JSONResponse({"detail": str(e)}, status_code=400)


@app.exception_handler(UnsafeValue)
async def _unsafe(_: Request, e: UnsafeValue):
    return JSONResponse({"detail": "rejected by input validation"}, status_code=400)


@app.exception_handler(topology.TopologyError)
async def _topo(_: Request, e: topology.TopologyError):
    return JSONResponse({"detail": str(e)}, status_code=503)


# ---------------------------------------------------------------- models
class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PingRequest(Strict):
    interval_ms: int = Field(100, ge=50, le=1000)
    duration_s: int = Field(900, ge=10, le=1800)


class CutRequest(Strict):
    mode: Literal["link", "silent"] = "link"


class ExperimentRequest(Strict):
    capture: bool = False


Auth = Depends(security.require_auth)
NodeName = Literal["r1", "r2", "r3", "pc1", "pc2"]


# ---------------------------------------------------------------- public
@app.get("/api/health")
async def health():
    return {"ok": True, "service": "shiva-web-dashboard", "version": VERSION, "time": time.time()}


@app.post("/api/auth/check")
async def auth_check(client: str = Auth):
    audit.write("auth:login", client=client, ok=True)
    return {"ok": True}


# ---------------------------------------------------------------- read-only
@app.get("/api/project")
async def project(_: str = Auth):
    i = config.read_project_info()
    keys = ("STUDENT_NAME", "MAJOR", "UNIVERSITY", "SUPERVISOR", "PROJECT_TITLE", "PROJECT_SUBTITLE")
    return {k.lower(): i.get(k) for k in keys} | {"project_dir": str(config.PROJECT_DIR)}


@app.get("/api/topology")
async def get_topology(_: str = Auth):
    return collector.topo or collector.load_topology()


@app.get("/api/state")
async def get_state(_: str = Auth):
    return collector.public_state()


@app.post("/api/state/refresh")
async def refresh(_: str = Auth):
    return (await collector.poll_once()) and collector.public_state()


@app.get("/api/ops")
async def get_ops(_: str = Auth):
    return ops.status()


@app.get("/api/events")
async def get_events(_: str = Auth):
    return list(hub.events)


@app.get("/api/devices/{node}")
async def device(node: NodeName, _: str = Auth):
    if collector.state.get("nodes", {}).get(node, {}).get("running") is not True:
        return {"node": node, "reachable": False, "status": collector.state.get("nodes", {}).get(node, {}).get("container", "unknown"),
                "error": "container is not running (backend-confirmed)", "expected": topology.node(collector.topo, node)}
    return await (devices.router(node) if node in config.ROUTERS else devices.host(node))


@app.post("/api/devices/{node}/traceroute")
async def device_traceroute(node: Literal["pc1", "pc2"], client: str = Auth):
    audit.write("traceroute", client=client, detail=node)
    return await devices.traceroute(node)


@app.get("/api/results/runs")
async def runs(_: str = Auth):
    return results.list_runs()


@app.get("/api/results/runs/{run}")
async def run(run: str = Path(pattern=config.RUN_ID_RE.pattern), _: str = Auth):
    d = results.run_detail(run)
    if not d:
        raise HTTPException(404, "run not found")
    return d


@app.get("/api/results/qa")
async def qa(_: str = Auth):
    return results.qa()


@app.get("/api/results/captures")
async def caps(_: str = Auth):
    return results.captures()


@app.get("/api/results/aggregate")
async def agg(_: str = Auth):
    return results.aggregate()


@app.get("/api/audit")
async def audit_tail(_: str = Auth):
    return audit.tail(200)


# ---------------------------------------------------------------- exports
def _download(content: str, name: str, media: str) -> Response:
    return Response(content, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})


def _session() -> dict:
    return {"exported": time.time(), "kind": "live-session", "note": "All values are backend measurements.",
            "measurement": ops.measure.summary() if ops.measure else ops.last_measure,
            "ping": ping.stats(), "ping_samples": ping.recent(), "events": list(hub.events),
            "operations": ops.history, "experiment_result": (ops.experiment_result or {}).get("flat")}


@app.get("/api/export/{what}.{fmt}")
async def export(what: Literal["runs", "session", "events", "qa"], fmt: Literal["json", "csv"], client: str = Auth):
    audit.write("export", client=client, detail=f"{what}.{fmt}")
    if what == "runs":
        data = results.list_runs()
        rows = data
    elif what == "session":
        data = _session()
        rows = data["ping_samples"]
    elif what == "events":
        data = rows = list(hub.events)
    else:
        data = results.qa()
        rows = data["qa"]["rows"]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    if fmt == "json":
        return _download(json.dumps(data, indent=2, default=str), f"shiva-{what}-{stamp}.json", "application/json")
    return _download(results.to_csv(rows), f"shiva-{what}-{stamp}.csv", "text/csv")


@app.get("/api/export/run/{run}.{fmt}")
async def export_run(run: str, fmt: Literal["json", "csv"], client: str = Auth):
    if not config.RUN_ID_RE.match(run):
        raise HTTPException(400, "invalid run id")
    d = results.run_detail(run)
    if not d:
        raise HTTPException(404, "run not found")
    audit.write("export", client=client, detail=f"run {run}.{fmt}")
    if fmt == "json":
        return _download(json.dumps(d, indent=2), f"shiva-run-{run}.json", "application/json")
    return _download(results.to_csv(d["probe_timeline"]), f"shiva-run-{run}-probes.csv", "text/csv")


# ---------------------------------------------------------------- state-changing (authenticated, audited)
@app.post("/api/lab/{action}")
async def lab(action: Literal["start", "stop", "restart"], client: str = Auth):
    return await ops.lifecycle(f"lab-{action}", client)


@app.post("/api/ping/start")
async def ping_start(req: PingRequest, client: str = Auth):
    return await ops.ping_start(req.interval_ms / 1000, req.duration_s, client)


@app.post("/api/ping/stop")
async def ping_stop(client: str = Auth):
    return await ops.ping_stop(client)


@app.post("/api/link/cut")
async def link_cut(req: CutRequest, client: str = Auth):
    return await ops.link_cut(req.mode, client)


@app.post("/api/link/restore")
async def link_restore(client: str = Auth):
    return await ops.link_restore(client)


@app.post("/api/experiments/{mode}")
async def experiment(mode: Literal["link", "silent"], req: ExperimentRequest, client: str = Auth):
    return await ops.experiment(mode, req.capture, client)


@app.post("/api/reset")
async def reset(client: str = Auth):
    return await ops.reset(client)


# ---------------------------------------------------------------- websocket
@app.websocket("/ws")
async def ws(websocket: WebSocket):
    client = websocket.client.host if websocket.client else None
    origin = websocket.headers.get("origin")
    origin_host = origin.split("://", 1)[-1] if origin else None
    if (not security.client_allowed(client) or not security.host_allowed(websocket.headers.get("host"))
            or (origin_host is not None and not security.host_allowed(origin_host))):
        await websocket.close(code=1008)
        return
    await websocket.accept()
    try:
        msg = await asyncio.wait_for(websocket.receive_json(), 5)
        if not (isinstance(msg, dict) and msg.get("type") == "auth"
                and security.check_token(str(msg.get("token", ""))[:200], client or "-")):
            await websocket.send_json({"type": "auth_failed"})
            await websocket.close(code=1008)
            return
    except (asyncio.TimeoutError, WebSocketDisconnect, ValueError, HTTPException):
        with contextlib.suppress(Exception):
            await websocket.close(code=1008)
        return
    q = hub.subscribe()
    try:
        await websocket.send_json({"type": "hello", "version": VERSION, "topology": collector.topo,
                                   "state": collector.public_state(), "ops": ops.status(),
                                   "events": list(hub.events)[-200:], "oplog": list(hub.oplog)[-300:],
                                   "ping_samples": ping.recent(600), "project": await project(client)})

        async def sender():
            while True:
                m = await q.get()
                await websocket.send_text(json.dumps(m, default=str))

        async def receiver():
            while True:
                m = await websocket.receive_text()
                if m == "ping":
                    await websocket.send_text('{"type":"pong"}')

        done, pending = await asyncio.wait([asyncio.create_task(sender()), asyncio.create_task(receiver())],
                                           return_when=asyncio.FIRST_COMPLETED)
        for t in pending:
            t.cancel()
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        hub.unsubscribe(q)


# ---------------------------------------------------------------- frontend (built SPA)
@app.get("/{path:path}", include_in_schema=False)
async def spa(path: str):
    dist = config.FRONTEND_DIST.resolve()
    if path == "api" or path.startswith("api/"):
        raise HTTPException(404)
    if path:
        f = (dist / path).resolve()
        if f.is_relative_to(dist) and f.is_file():
            return FileResponse(f)
    index = dist / "index.html"
    if index.is_file():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return PlainTextResponse("Frontend not built yet - run web-dashboard/install.sh", status_code=503)
