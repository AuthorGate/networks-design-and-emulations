#!/usr/bin/env python3
# Sh!Va Interactive Network Dashboard - Ahmad Noman Hamad
# Network and Information Security, An-Najah National University - Supervisor: Dr. Jehad Hamamreh
"""End-to-end browser test of the web dashboard (headless Chromium via Playwright).

Drives the real UI against the running backend and the real lab:
simulation scenario, login, live topology/path, device inspector, Arabic RTL,
presentation mode, results, live link cut + restore through the buttons, and
(optionally, --disconnect) backend disconnection handling.

Usage: python ui_e2e.py <screenshot-dir> [--live-cut] [--disconnect]

Test-only setup used on this VM (user space, no sudo, nothing installed system-wide):
  venv with `pip install playwright` + `playwright install --only-shell chromium`;
  Chromium libraries missing on the server VM were extracted from `apt-get download`
  packages into ~/.local/share/shiva-web-dashboard/uitest-libs and passed through
  LD_LIBRARY_PATH; fonts (DejaVu) through FONTCONFIG_FILE.
The access token is read from the token file and never printed.
"""
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("SHIVA_URL", "http://127.0.0.1:8088")
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
STATE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "shiva-netlab/web-dashboard"
TOKEN = (STATE / "access-token").read_text().strip()
WEB = Path(__file__).resolve().parents[1]
results: list[tuple[str, bool, str]] = []


def check(name, fn):
    try:
        detail = fn() or ""
        results.append((name, True, str(detail)))
        print(f"PASS  {name} {detail}")
    except Exception as e:  # noqa: BLE001
        results.append((name, False, str(e).splitlines()[0][:200]))
        print(f"FAIL  {name}: {str(e).splitlines()[0][:200]}")


with sync_playwright() as p:
    browser = p.chromium.launch(args=["--no-sandbox"])
    ctx = browser.new_context(viewport={"width": 1680, "height": 1050}, device_scale_factor=1)
    # headless Chromium fullscreens to an 800x600 virtual screen; stub the API so the
    # presentation screenshots show the real layout (fullscreen itself is a browser feature)
    ctx.add_init_script("Element.prototype.requestFullscreen = function () { return Promise.resolve(); };")
    page = ctx.new_page()
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    shot = lambda n: page.screenshot(path=str(OUT / f"{n}.png"), full_page=False)  # noqa: E731

    page.goto(BASE)
    check("login dialog shown on first visit", lambda: expect(page.get_by_text("Access token")).to_be_visible())
    shot("01-login")

    # ---------------- Simulation mode (no backend data used)
    page.get_by_role("button", name=re.compile("Continue in Simulation")).click()
    check("simulation banner visible", lambda: expect(page.get_by_text(re.compile("SIMULATION MODE")).first).to_be_visible())
    check("all 5 devices drawn", lambda: [expect(page.locator(f".react-flow__node[data-id='{n}']")).to_be_visible() for n in ("r1", "r2", "r3", "pc1", "pc2")] and "5 nodes")
    check("all 5 links drawn", lambda: expect(page.locator(".react-flow__edge")).to_have_count(5))
    check("interface/IP labels from netlab data", lambda: expect(page.get_by_text("10.1.0.9/30").first).to_be_visible())
    check("sim primary path", lambda: expect(page.get_by_text("PC1 → R2 → R3 → PC2").first).to_be_visible())
    page.get_by_role("button", name=re.compile("Play full scenario · Physical")).click()
    page.wait_for_timeout(4500)
    check("sim failover path after cut", lambda: expect(page.get_by_text("PC1 → R2 → R1 → R3 → PC2").first).to_be_visible(timeout=5000))
    check("sim link-down indicator", lambda: expect(page.get_by_text("✕ LINK DOWN").first).to_be_visible())
    check("sim events labelled simulated", lambda: expect(page.get_by_text("simulated").first).to_be_visible())
    shot("02-simulation-failover")
    page.wait_for_timeout(9000)
    check("sim returns to primary path", lambda: expect(page.get_by_text("PC1 → R2 → R3 → PC2").first).to_be_visible(timeout=8000))
    shot("03-simulation-restored")

    # ---------------- wrong token is rejected
    page.get_by_role("button", name="Sign in").first.click()
    page.locator("#tok").fill("wrong-token-value")
    page.locator("form").get_by_role("button", name="Sign in").click()
    check("invalid token rejected", lambda: expect(page.get_by_text("Invalid token")).to_be_visible())

    # ---------------- Live mode
    page.locator("#tok").fill(TOKEN)
    page.locator("form").get_by_role("button", name="Sign in").click()
    check("live banner", lambda: expect(page.get_by_text(re.compile("LIVE MODE")).first).to_be_visible(timeout=10000))
    check("websocket connected", lambda: expect(page.get_by_text(re.compile(r"^Connected")).first).to_be_visible(timeout=10000))
    check("lab RUNNING (5/5) from backend", lambda: expect(page.get_by_text("RUNNING (5/5)").first).to_be_visible(timeout=10000))
    check("live measured primary path", lambda: expect(page.get_by_text("PC1 → R2 → R3 → PC2").first).to_be_visible(timeout=10000))
    check("FIB path confirmed by traceroute", lambda: expect(page.get_by_text(re.compile("traceroute ✓"))).to_be_visible(timeout=15000))
    check("live adjacency tiles 6/6", lambda: expect(page.get_by_text("6/6").first).to_be_visible())
    check("identity names styled bright red",
          lambda: page.locator(".identity-name").first.evaluate("e => getComputedStyle(e).color") == "rgb(255, 31, 61)" or (_ for _ in ()).throw(AssertionError("colour mismatch")))
    shot("04-live-dashboard")

    # ---------------- Device inspector
    page.locator(".react-flow__node[data-id='r2']").click()
    check("router inspector: OSPF neighbours live", lambda: expect(page.get_by_text("Full/-").first).to_be_visible(timeout=10000))
    check("router inspector: running config", lambda: expect(page.get_by_text(re.compile("ospf router-id 10.0.0.2"))).to_be_visible())
    shot("05-inspector-r2")
    page.get_by_role("button", name="Close").click()
    page.locator(".react-flow__node[data-id='pc1']").click()
    check("host inspector: connectivity", lambda: expect(page.get_by_text("REACHABLE")).to_be_visible(timeout=15000))
    page.get_by_role("button", name="Run traceroute").click()
    check("host inspector: traceroute", lambda: expect(page.locator("aside").get_by_text("PC1 → R2 → R3 → PC2")).to_be_visible(timeout=20000))
    shot("06-inspector-pc1")
    page.get_by_role("button", name="Close").click()

    # ---------------- Arabic / RTL
    page.get_by_role("button", name="العربية").click()
    check("Arabic RTL layout", lambda: (page.evaluate("document.documentElement.dir") == "rtl" or (_ for _ in ()).throw(AssertionError("dir!=rtl"))) and "dir=rtl")
    check("Arabic labels", lambda: expect(page.get_by_text("مخطط الشبكة")).to_be_visible())
    shot("07-arabic-rtl")
    page.get_by_role("button", name="English").first.click()

    # ---------------- Results
    page.get_by_role("button", name="Results & Evidence").click()
    check("results: failover runs listed", lambda: expect(page.get_by_text("20261127-222504-link").first).to_be_visible(timeout=10000))
    check("results: before/during/after", lambda: expect(page.get_by_text("PC1 → R2 → R1 → R3 → PC2").first).to_be_visible(timeout=10000))
    shot("08-results")
    with page.expect_download() as dl:
        page.get_by_role("button", name="Runs · CSV").click()
    check("CSV export downloads", lambda: (dl.value.suggested_filename.endswith(".csv") or (_ for _ in ()).throw(AssertionError("bad name"))) and dl.value.suggested_filename)
    page.get_by_role("button", name=re.compile("Quality assurance")).click()
    check("results: QA 32 PASS", lambda: expect(page.get_by_text(re.compile(r"PASS 3\d / FAIL 0"))).to_be_visible(timeout=5000))
    shot("09-qa")
    page.get_by_role("button", name="Dashboard").click()

    # ---------------- Presentation mode
    page.get_by_role("button", name="Presentation").click()
    check("presentation: large controls", lambda: expect(page.get_by_role("button", name="Cut R2-R3 Link").last).to_be_visible())
    page.wait_for_timeout(800)
    shot("10-presentation")

    if "--live-cut" in sys.argv:
        page.get_by_role("button", name="Start Continuous Ping").last.click()
        page.wait_for_timeout(3000)
        page.get_by_role("button", name="Cut R2-R3 Link").last.click()
        check("LIVE: link down shown after backend confirmation", lambda: expect(page.get_by_text("✕ LINK DOWN").last).to_be_visible(timeout=10000))
        check("LIVE: measured alternate path", lambda: expect(page.get_by_text("PC1 → R2 → R1 → R3 → PC2").first).to_be_visible(timeout=10000))
        check("LIVE: explanation step ticked by observed event", lambda: expect(page.get_by_text("6. Routing and forwarding tables change").last).to_be_visible(timeout=10000))
        page.wait_for_timeout(3500)
        shot("11-live-cut-presentation")
        page.get_by_role("button", name="Restore R2-R3 Link").last.click()
        check("LIVE: primary path only after verification", lambda: expect(page.get_by_text("PC1 → R2 → R3 → PC2").first).to_be_visible(timeout=30000))
        page.wait_for_timeout(2500)
        shot("12-live-restored-presentation")
        page.get_by_role("button", name="Stop Continuous Ping").last.click()
        page.wait_for_timeout(1500)
    page.get_by_role("button", name="Exit presentation").click()

    if "--disconnect" in sys.argv:
        subprocess.run([str(WEB / "stop.sh")], check=True, capture_output=True)
        check("backend down: stale/offline banner", lambda: expect(page.get_by_text(re.compile("Backend unreachable"))).to_be_visible(timeout=20000))
        check("backend down: nothing claimed operational", lambda: expect(page.get_by_text("UNKNOWN").first).to_be_visible(timeout=15000))
        shot("13-backend-disconnected")
        subprocess.run([str(WEB / "start.sh")], check=True, capture_output=True)
        check("backend back: reconnects automatically", lambda: expect(page.get_by_text(re.compile(r"^Connected")).first).to_be_visible(timeout=40000))
        check("backend back: RUNNING again", lambda: expect(page.get_by_text("RUNNING (5/5)").first).to_be_visible(timeout=15000))

    relevant = [e for e in errors if "WebSocket" not in e and "Failed to load resource" not in e]
    check("no JavaScript errors in console", lambda: (not relevant or (_ for _ in ()).throw(AssertionError("; ".join(relevant[:3])))) and f"{len(errors)} total console errors (ws/resource during disconnect test excluded)")
    browser.close()

fails = [r for r in results if not r[1]]
print(f"\nUI E2E: {len(results) - len(fails)} PASS / {len(fails)} FAIL")
sys.exit(1 if fails else 0)
