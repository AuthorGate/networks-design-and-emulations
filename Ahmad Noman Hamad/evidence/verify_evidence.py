#!/usr/bin/env python3
"""Recompute the paper's statistics from the 17 raw run folders and compare them with
   (a) data/failover-runs-all.csv and failover-stats.json,
   (b) the LaTeX summary table (paper/LaTeX-Source/table_stats.tex),
   (c) the numbers shown in the interactive presentation.
Read-only. Usage (from this folder):  python verify_evidence.py
"""
import csv, json, re, statistics, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RUNS = ROOT / "netlab-project" / "results" / "failover"
problems, checks = [], 0

def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        problems.append(msg)

# ---- 1. raw runs -------------------------------------------------------------------------
runs = sorted(p for p in RUNS.iterdir() if p.is_dir() and re.match(r"\d{8}-\d{6}-(link|silent)$", p.name))
link = [r for r in runs if r.name.endswith("-link")]
silent = [r for r in runs if r.name.endswith("-silent")]
print(f"raw run folders: {len(runs)}  (physical/link: {len(link)}, silent: {len(silent)})")
check(len(link) == 12 and len(silent) == 5, "expected 12 physical + 5 silent runs")

required = ["summary.json", "probe.csv", "events.csv", "experiment.log", "route-monitor.csv", "nbr-monitor.csv",
            "r2-ip-monitor-route.log", "before-traceroute-pc1-pc2.txt", "during-traceroute-pc1-pc2.txt", "after-traceroute-pc1-pc2.txt"]
for r in runs:
    for f in required:
        check((r / f).exists(), f"{r.name}: missing {f}")

def raw(r):
    s = json.loads((r / "summary.json").read_text())
    # independent recount of lost probes from probe.csv
    with open(r / "probe.csv") as fh:
        rows = list(csv.DictReader(fh))
    lost = sum(1 for x in rows if x["status"] != "OK")
    check(lost == s["packets_lost"], f"{r.name}: probe.csv lost={lost} vs summary {s['packets_lost']}")
    check(len(rows) == s["packets_sent"], f"{r.name}: probe.csv rows={len(rows)} vs summary sent {s['packets_sent']}")
    return {"lost": s["packets_lost"], "outage_ms": sum(w["duration_ms_estimate"] for w in s["outage_windows"]),
            "nbr_loss_ms": s["ospf_neighbor_loss_detected_ms_after_link_down"],
            "fib_fail_ipmon_ms": s["fib_switch_to_alternate_ms_after_link_down_ipmonitor"],
            "adj_restored_ms": s["ospf_adjacency_restored_ms_after_link_up"],
            "fib_restore_ipmon_ms": s["fib_restored_to_direct_ms_after_link_up_ipmonitor"]}

data = {"link": {r.name: raw(r) for r in link}, "silent": {r.name: raw(r) for r in silent}}

# ---- 2. compare with the paper dataset (CSV) ---------------------------------------------
csvp = HERE / "data" / "failover-runs-all.csv"
with open(csvp) as fh:
    paper = {row["run"]: row for row in csv.DictReader(fh)}
check(len(paper) == 17, "paper CSV should have 17 runs")
for mode in data:
    for run, v in data[mode].items():
        row = paper.get(run)
        check(row is not None, f"{run} missing from paper CSV")
        if not row: continue
        for k in v:
            check(abs(float(row[k]) - v[k]) < 0.05, f"{run}.{k}: raw {v[k]} vs paper CSV {row[k]}")

# ---- 3. statistics vs failover-stats.json and the LaTeX table ----------------------------
stats = json.loads((HERE / "data" / "failover-stats.json").read_text())
tex = (ROOT / "paper" / "LaTeX-Source" / "table_stats.tex").read_text()
summary = {}
for mode in data:
    for k in ("lost", "outage_ms", "nbr_loss_ms", "fib_fail_ipmon_ms", "adj_restored_ms", "fib_restore_ipmon_ms"):
        vals = [v[k] for v in data[mode].values()]
        med, lo, hi = statistics.median(vals), min(vals), max(vals)
        summary[f"{mode}.{k}"] = (med, lo, hi)
        st = stats[f"{mode}.{k}"]
        check(abs(st["median"] - med) < 0.06 and abs(st["min"] - lo) < 0.06 and abs(st["max"] - hi) < 0.06,
              f"{mode}.{k}: recomputed {med}/{lo}/{hi} vs stats.json {st['median']}/{st['min']}/{st['max']}")

def fmt(x, d=1): return f"{x:.{d}f}"
expect_tex = [
    f"Lost probes & {summary['link.lost'][0]:.0f} [{summary['link.lost'][1]:.0f}--{summary['link.lost'][2]:.0f}] & {summary['silent.lost'][0]:.0f} [{summary['silent.lost'][1]:.0f}--{summary['silent.lost'][2]:.0f}]",
    f"Outage (ms) & {fmt(summary['link.outage_ms'][0])} [{fmt(summary['link.outage_ms'][1])}--{fmt(summary['link.outage_ms'][2])}] & {fmt(summary['silent.outage_ms'][0])} [{fmt(summary['silent.outage_ms'][1])}--{fmt(summary['silent.outage_ms'][2])}]",
    f"[{fmt(summary['link.nbr_loss_ms'][1])}--{fmt(summary['link.nbr_loss_ms'][2])}]",
    f"[{fmt(summary['silent.fib_fail_ipmon_ms'][1])}--{fmt(summary['silent.fib_fail_ipmon_ms'][2])}]",
]
for e in expect_tex:
    check(e in tex, f"LaTeX table does not contain: {e}")

# ---- 4. presentation numbers -------------------------------------------------------------
html = (ROOT / "presentation" / "SHIVA-Interactive-Presentation.html").read_text(encoding="utf-8")
m = re.search(r"const DATA = \{(.*?)\n\};", html, re.S)
check(m is not None, "presentation DATA block not found")
if m:
    block = m.group(1)
    def num(mode, key):
        mm = re.search(mode + r": \{[^}]*?" + key + r": ([0-9.]+)", block, re.S)
        return float(mm.group(1)) if mm else None
    check(num("physical", "outage") == round(summary["link.outage_ms"][0], 1), "presentation physical outage")
    check(num("silent", "outage") == round(summary["silent.outage_ms"][0], 1), "presentation silent outage")
    check(num("physical", "detect") == round(summary["link.nbr_loss_ms"][0], 1), "presentation physical detect")
    check(num("silent", "detect") == round(summary["silent.nbr_loss_ms"][0], 1), "presentation silent detect")
    check(abs(num("physical", "fib") - summary["link.fib_fail_ipmon_ms"][0]) < 0.06, "presentation physical fib")
    check(num("silent", "fib") == round(summary["silent.fib_fail_ipmon_ms"][0], 1), "presentation silent fib")
    for mode, key in (("physical", "link"), ("silent", "silent")):
        for run, v in re.findall(r'\["(\d{8}-\d{6})",([0-9.]+)\]', block):
            pass
    pr = dict(re.findall(r'\["(\d{8}-\d{6})",([0-9.]+)\]', block))
    for mode in data:
        for run, v in data[mode].items():
            rid = run.rsplit("-", 1)[0]
            check(rid in pr and abs(float(pr[rid]) - v["outage_ms"]) < 0.05, f"presentation per-run outage {run}")
    ratio = summary["silent.outage_ms"][0] / summary["link.outage_ms"][0]
    check(round(ratio) == 175, f"ratio {ratio}")
    check("3502.8" in html and "n = 12" in html and "n = 5" in html, "presentation labels")

# ---- 5. theory window ------------------------------------------------------------------------
for run, v in data["silent"].items():
    check(3000 <= v["outage_ms"] <= 4000, f"{run}: silent outage {v['outage_ms']} outside the 3-4 s window")

print("\nMetric                     physical median [min-max]        silent median [min-max]")
for k in ("lost", "outage_ms", "nbr_loss_ms", "fib_fail_ipmon_ms", "adj_restored_ms", "fib_restore_ipmon_ms"):
    a, b = summary[f"link.{k}"], summary[f"silent.{k}"]
    print(f"{k:<26} {a[0]:>9.1f} [{a[1]:.1f}-{a[2]:.1f}]".ljust(60) + f"{b[0]:>9.1f} [{b[1]:.1f}-{b[2]:.1f}]")
print(f"\nchecks: {checks}   problems: {len(problems)}")
for p in problems:
    print("  PROBLEM:", p)
sys.exit(1 if problems else 0)
