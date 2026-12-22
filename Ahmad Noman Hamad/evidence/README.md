# Research data

Two interrupted runs are kept separately in
[`interrupted-runs/`](../netlab-project/results/interrupted-runs/README.md) and are not used in any result.

| Item | Content |
|---|---|
| `data/failover-runs-all.csv`, `.json` | all 17 recorded runs (12 physical, 5 silent) |
| `data/failover-stats.json` | medians and ranges used in the paper |
| `data/live-session-20261209-events.json` | event log of the dashboard demonstration |
| `screenshots/`, `terminal-output/` | real dashboard screenshots and command output, 2026-12-09 (the student ID is masked) |
| `scripts/build_data.py`, `gen_tables.py` | build the dataset and the LaTeX tables from the raw runs |
| `verify_evidence.py` | recomputes every statistic from the raw runs and compares it with the dataset, the paper table and the presentation |

The raw runs are in [`../netlab-project/results/failover/`](../netlab-project/results/failover/) and the packet
captures in [`../netlab-project/captures/`](../netlab-project/captures/). `aggregate.md` in the raw folder is an
older summary of the first ten runs; the statistics above cover all 17 runs.

```
python evidence/verify_evidence.py
```
