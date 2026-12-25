# Sh!Va Interactive Network Dashboard

**Network Automation, Dynamic Routing and Failover Analysis**

| | |
|---|---|
| Student | **Ahmad Noman Hamad** |
| Major | Network and Information Security |
| University | An-Najah National University |
| Supervisor | **Dr. Jehad Hamamreh** |

An independent, browser-based extension of the **Sh!Va Network Automation Lab**
(netlab + containerlab + FRRouting + OSPF). It visualises the real five-node lab,
lets you fail and restore the R2–R3 link from the browser, explains every OSPF
step, and measures what actually happens. It **reuses** the project's scripts,
data model and evidence and does **not modify any existing file**.

---

## 1. Quick start (copy & paste)

On the **Ubuntu VM** (in the project directory):

```bash
cd ~/Ahmad-Netlab-Project
./web-dashboard/install.sh        # first time only (no sudo; ~2 minutes)
./scripts/start.sh                # the lab itself, if it is not running yet
./web-dashboard/start.sh          # prints the access token and the Windows command
```

On **Windows** (PowerShell), keep this window open while you use the dashboard:

```powershell
ssh -N -L 8088:127.0.0.1:8088 shiva@192.168.244.129
```

Then open **http://127.0.0.1:8088** in the Windows browser (Chrome / Edge / Firefox)
and paste the access token printed by `start.sh`.

Stop the dashboard (the lab keeps running):

```bash
./web-dashboard/stop.sh
```

Status / token location / logs:

```bash
./web-dashboard/status.sh
cat ~/.local/state/shiva-netlab/web-dashboard/access-token
```

> The VM address `192.168.244.129` and user `shiva` are what `start.sh` detected on
> this machine; it always prints the exact command for the current address.

---

## 2. Architecture

```
 Windows browser ──SSH tunnel (127.0.0.1:8088)──► Ubuntu VM
                                                   │
   React + TypeScript SPA (Vite build)  ◄──────────┤  FastAPI (uvicorn, user "shiva", NOT root)
   React Flow · Tailwind · Framer Motion           │   ├─ REST  /api/*   (Bearer token)
   Lucide · Recharts                               │   ├─ WebSocket /ws  (token in first message)
                                                   │   ├─ collector: polls the lab every 2 s
                                                   │   └─ operations: allowlisted actions only
                                                   ▼
                     docker exec / vtysh (fixed commands) ──► clab-shiva-{r1,r2,r3,pc1,pc2}
                     scripts/start.sh · stop.sh · restart.sh · failover.sh   (unchanged)
                     tools/icmp_probe.py (continuous ping inside pc1)        (unchanged)
                     results/ · captures/ (read-only evidence)
```

| Piece | Location |
|---|---|
| Backend (FastAPI) | `web-dashboard/backend/app/` (`main.py`, `collector.py`, `operations.py`, `ping.py`, `devices.py`, `results.py`, `security.py`, `runner.py`, `topology.py`, `hub.py`, `config.py`) |
| Backend venv | `web-dashboard/backend/.venv` (separate from the project `.venv`; netlab untouched) |
| Frontend source | `web-dashboard/frontend/src/` |
| Frontend build | `web-dashboard/frontend/dist/` (served by the backend – one origin, one port) |
| Node.js + `node_modules` | `~/.local/share/shiva-web-dashboard/` (outside the project; `frontend/node_modules` is a symlink) |
| Token, audit log, server log, pid, link state | `~/.local/state/shiva-netlab/web-dashboard/` (same state root as the project's lifecycle lock) |

**Where the data comes from (nothing invented):**

* Nodes, interface names, IPv4 addresses, links, LANs, router IDs, OSPF timers:
  `results/netlab-nodes.json` (`netlab inspect --format json nodes`, the file `tools/labdata.py` uses).
* OSPF interface costs: read live with `vtysh -c 'show ip ospf interface json'` (all are 10).
* Simulation Mode uses `frontend/src/data/topology.json`, exported from the same data by
  `backend/tools/export_topology.py` (re-run with `./web-dashboard/install.sh --refresh-topology`).

---

## 3. The two modes

### Simulation Mode (no backend or containers needed)
* Runs completely in the browser; choose **Continue in Simulation Mode** on the sign-in dialog
  or the **Simulation** switch in the header.
* A yellow **SIMULATION MODE** banner, `SIMULATED` badges on every panel and `SIM` on every
  metric tile make clear that nothing is a measurement. Simulated events have source `simulated`.
* Timing model is derived from the real configuration (Hello 1 s, Dead 4 s, SPF throttle 10/50/500 ms)
  and covers: normal operation, physical failure, silent failure, OSPF convergence, alternative path,
  restoration and return to the primary path (**Play full scenario** buttons).

### Live Mode (the real lab)
* Requires sign-in. The header shows **Connected / Disconnected** and the time of the
  **last successful update**.
* Every 2 s the backend reads container states, interfaces (`ip -j link`), qdiscs (`tc -j qdisc`),
  FIB routes to both host LANs (`ip -j route`) and OSPF neighbours (`vtysh … json`) on all nodes.
* A link is drawn **green** only if both interfaces are UP, no netem is present **and** the OSPF
  adjacency is FULL on both routers; **red** if an interface is down; **amber** (degraded / silent
  failure) if the interfaces are UP but netem is present or OSPF is not FULL; **grey** when there is
  no data. If the backend is unreachable or data is older than 10 s, **everything turns grey/UNKNOWN**
  and a red banner explains why — nothing is claimed operational without backend confirmation.
* The **current path** is computed by walking the routers' kernel FIBs hop by hop (PC1 → its
  gateway → each router's route to the PC2 LAN). A real `traceroute` PC1 → PC2 runs every 6 s; when it
  agrees the path label shows `router FIBs + traceroute ✓`.

---

## 4. Controls

| Button | Live Mode does | Simulation Mode does |
|---|---|---|
| Start / Stop / Restart Network | runs `scripts/start.sh`, `stop.sh`, `restart.sh` (output streamed to *Operation output*) | disabled (lab lifecycle is never simulated) |
| Start / Stop Continuous Ping | `tools/icmp_probe.py` inside pc1 → PC2 every 100 ms | simulated probes |
| Cut R2-R3 Link – *Physical* | `ip link set eth2 down` on R2 (as `failover.sh --mode link`) | simulated |
| Cut R2-R3 Link – *Silent* | `tc qdisc … netem loss 100%` on R2 eth2 and R3 eth2 (as `failover.sh --mode silent`) | simulated |
| Restore R2-R3 Link | `ip link set eth2 up` + removes netem on both ends, then **waits until OSPF is FULL and R2's FIB is back on eth2** before reporting success | simulated |
| Run Link / Silent Failure Experiment | runs the unchanged `scripts/failover.sh --mode link|silent [--capture]` (≈50 s); results appear in *Results & Evidence* | plays the full scripted scenario |
| Reset Experiment | cancels a running experiment (failover.sh's own cleanup trap restores the link), stops the ping, restores both failure mechanisms and verifies convergence | resets the simulation |

Only the R2–R3 data-plane interfaces (names taken from the netlab data, never `eth0`) can be touched.

### Measurements (Live)
| Metric | Definition | Source / resolution |
|---|---|---|
| Connectivity outage | first lost probe → first delivered probe | icmp_probe.py, ± probe interval (100 ms; failover.sh uses 20 ms) |
| OSPF detection | cut → R3 no longer FULL on R2 | in-container monitor on R2, ~60 ms |
| Routing convergence | cut → R2 FIB to PC2 LAN leaves eth2 | same monitor |
| Forwarding recovery | cut → first delivered probe after the outage | icmp_probe.py |
| Adjacency restored / Route returned | restore → FULL / restore → FIB back on eth2 | same monitor |

Start the continuous ping **before** cutting the link, otherwise the outage cannot be measured
(the dashboard says *not measured* instead of guessing).

---

## 5. Presentation Mode (university demonstration)

Click **Presentation**: full screen, large topology with animated packets, the academic identity,
large Cut/Restore buttons, the explanation panel and live metrics. `Esc` or **Exit presentation** leaves it.
English/Arabic can be switched inside Presentation Mode.

**Demonstration procedure**

1. Ubuntu: `./scripts/status.sh -q` → `RUNNING (5/5)` (else `./scripts/start.sh`), then `./web-dashboard/start.sh`.
2. Windows: run the SSH tunnel command, open http://127.0.0.1:8088, sign in, select **Live**.
3. Show the topology (click R2 → inspector: interfaces, OSPF neighbours, routing table, config).
4. **Presentation** → **Start Continuous Ping** (packets move PC1 → R2 → R3 → PC2).
5. *Physical* → **Cut R2-R3 Link**: link turns red, explanation steps tick as events are observed,
   path becomes PC1 → R2 → R1 → R3 → PC2, outage ≈ one probe.
6. **Restore R2-R3 Link**: primary path is drawn only after the backend verifies it.
7. *Silent* → **Cut** again: link stays UP but amber; traffic is lost for ≈ 3–4 s until the Dead timer fires.
   **Restore**.
8. Optional: **Run Link Failure Experiment**, then *Results & Evidence* → select the new run → export JSON/CSV.
9. Fallback without the lab: Simulation Mode → **Play full scenario**.

---

## 6. Results & Evidence

Read-only views of the existing evidence:
* `results/failover/<run>/` – all link and silent runs: probes, loss, outage, OSPF detection,
  FIB failover/restore, before/during/after traceroutes, FIBs, OSPF neighbours and routes, probe timeline chart,
  link-vs-silent comparison (medians of all runs).
* `captures/*analysis.md` – packet capture summaries (ICMP / OSPF packet types and counts).
* `results/qa-checklist.md`, `results/test-summary.json`, `results/stale-lock-regression.json`.
* Exports: failover runs (JSON/CSV), a single run (JSON / probe CSV), the live session
  (measurements, ping samples, events – JSON), events (CSV), QA (CSV).

---

## 7. Security

* Backend runs as the normal user (member of `docker`, exactly like the existing scripts) – **never root**,
  no sudo, firewall untouched, Docker socket never exposed to the browser.
* Binds to **127.0.0.1** by default; access from Windows through the SSH tunnel.
* Every `/api` call except `/api/health` needs the 256-bit **Bearer token** (file mode 0600, outside the project);
  the WebSocket requires it in its first message. Failed token attempts are rate-limited (10/min per client).
* Only **fixed, allowlisted operations** exist (enumerated paths, `Literal` parameters, strict bodies that
  reject unknown fields). There is **no** endpoint that accepts a command, interface, address or file name.
  The backend never spawns a host shell; values used inside in-container commands come from the netlab data
  model and must match strict patterns; vtysh commands are allowlisted (show commands only).
* Client-address allowlist (loopback; with `--lan` also the VM's /24), Host-header and WebSocket Origin
  checks (DNS-rebinding protection), CSP / X-Frame-Options / nosniff headers.
* Bounded timeouts on every process (8 s probes, 240 s experiments, 900 s start, 300 s stop) with
  process-group kill.
* One exclusive operation at a time (HTTP 409 otherwise). Lab-mutating operations also take the project's
  **shared lifecycle flock** (`~/.local/state/shiva-netlab/lifecycle.lock`) non-blockingly, so a CLI
  `start.sh`/`stop.sh`/`restart.sh` can never run in the middle of a cut or experiment, and the dashboard
  refuses to act while a CLI lifecycle operation holds the lock.
* **Safe restoration:** a manual cut is recorded in `link-state.json`; `stop.sh` (graceful shutdown) restores
  the link, and after a crash the next start restores it automatically (`SHIVA_WEB_AUTO_RESTORE=1`, default).
  The running configuration shown in the inspector has password/secret/key/community lines redacted.
* **Audit log** (JSON lines, mode 0600): `~/.local/state/shiva-netlab/web-dashboard/audit.log`
  (logins, every operation start/end with client address, exports, auto-restores).

### Optional: LAN access without SSH
```bash
./web-dashboard/stop.sh && ./web-dashboard/start.sh --lan
```
Binds to the VM address and accepts only clients from its /24 (token still required). Prefer the SSH tunnel.

---

## 8. Troubleshooting

| Symptom | Fix |
|---|---|
| `backend not installed` / `frontend not built` | `./web-dashboard/install.sh` |
| Browser cannot open http://127.0.0.1:8088 on Windows | the SSH tunnel window must stay open; check `./web-dashboard/status.sh` on the VM; port 8088 busy on Windows → use `ssh -N -L 9088:127.0.0.1:8088 …` and open http://127.0.0.1:9088 |
| `port 8088 is already in use` | `./web-dashboard/stop.sh`, or `SHIVA_WEB_PORT=8090 ./web-dashboard/start.sh` (adjust the tunnel) |
| *Invalid token* | `cat ~/.local/state/shiva-netlab/web-dashboard/access-token` (no spaces). To rotate: stop, delete that file, start |
| Red *Backend unreachable* banner | backend stopped or tunnel closed; it reconnects automatically when back |
| Lab shows `STOPPED` / `BLOCKED` | `./scripts/start.sh`; `BLOCKED` = user cannot reach Docker (`groups` must list `docker`) |
| *a lab lifecycle operation is running* | a CLI start/stop/restart holds the shared lock – wait for it |
| Link left in a strange state | **Reset Experiment** (or `./web-dashboard/stop.sh && ./web-dashboard/start.sh`, which auto-restores) |
| Logs | `~/.local/state/shiva-netlab/web-dashboard/server.log`, `audit.log` |

---

## 9. Tests

```bash
cd ~/Ahmad-Netlab-Project/web-dashboard
(cd backend && .venv/bin/python -m pytest -q tests)                  # 61 backend unit tests (no lab needed)
(cd frontend && PATH=$HOME/.local/share/shiva-web-dashboard/node/bin:$PATH npm test)   # simulation engine tests
```

`tests/ui_e2e.py` is a headless-browser end-to-end test (Playwright) that drives the real UI against the
running backend and lab (`--live-cut` also cuts and restores the link through the buttons,
`--disconnect` stops/starts the backend). Playwright is not part of the dashboard runtime; see the
header of that file for how it was run.

---

## 10. Limitations

* Control-plane timings in the dashboard are polled (≈60 ms resolution) and the dashboard probe runs at
  100 ms; for publication-grade numbers use **Run … Experiment** (failover.sh: 20 ms probes + `ip monitor`).
* Only the R2–R3 link can be failed (the link studied by the project's experiment).
* One backend worker; live state is in memory (the event history restarts with the backend).
* Interrupted experiments leave an incomplete `results/failover/<run>` folder without `summary.json`
  (shown nowhere; safe to move away).
* The frontend is one minified ~1 MB JavaScript bundle (≈320 kB gzip); fine over a LAN or SSH tunnel.
