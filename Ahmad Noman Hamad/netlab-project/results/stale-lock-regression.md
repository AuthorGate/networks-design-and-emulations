# Stale netlab.lock regression test

Generated 2026-11-28T10:15:07+00:00 by `scripts/test-stale-lock.sh` (real Docker/netlab, no mocks).
Full log: `logs/stale-lock-regression-20261128-101313.log`. Lock backups: `/home/shiva/.local/state/shiva-netlab/lock-backups`.

**Run status: complete** - **PASS 48 / FAIL 0**

| Scenario | Check | Result |
|---|---|---|
| S1 | lab running with netlab.lock present | **PASS** |
| S1 | recover_stale_lock refuses an active lock (rc=1, decision=active) | **PASS** |
| S1 | start.sh on running lab: exit 0, 'already running' | **PASS** |
| S1 | active lock unchanged (inode/mtime/size) | **PASS** |
| S1 | no backup created for active lock | **PASS** |
| S2 | reproduced: 0 lab containers and netlab.lock present | **PASS** |
| S2 | header status is exactly 'STOPPED' (no leftover-lock message), exit 1 | **PASS** |
| S2 | reproduced: raw 'netlab up' fails with 'Cannot start another lab' | **PASS** |
| S2 | Docker query failure: recovery refused (rc=3), lock untouched | **PASS** |
| S2 | Docker query failure: start.sh blocked (exit 3), lock untouched | **PASS** |
| S2 | start.sh recovered automatically (exit 0) | **PASS** |
| S2 | no 'Cannot start another lab' error | **PASS** |
| S2 | stale lock backed up (exactly one new backup) | **PASS** |
| S2 | backup + .info sidecar exist, outside the submission directory | **PASS** |
| S2 | all 5 nodes running | **PASS** |
| S2 | PC1 <-> PC2 ping after recovery | **PASS** |
| S2 | new netlab.lock written by netlab up | **PASS** |
| S3 | reproduced: 5 exited containers, 0 running, lock present | **PASS** |
| S3 | header status is exactly 'STOPPED' with exited containers, exit 1 | **PASS** |
| S3 | start.sh recovered automatically (exit 0) | **PASS** |
| S3 | no 'Cannot start another lab' error | **PASS** |
| S3 | all 5 nodes running | **PASS** |
| S3 | PC1 <-> PC2 ping after recovery | **PASS** |
| S4 | reproduced: 3 running, 2 exited | **PASS** |
| S4 | start.sh recovered partial lab (exit 0) | **PASS** |
| S4 | all 5 nodes running | **PASS** |
| S4 | PC1 <-> PC2 ping after recovery | **PASS** |
| S5 | both start.sh runs exit 0 | **PASS** |
| S5 | second run waited on the lifecycle lock | **PASS** |
| S5 | exactly one deployment (second run: 'already running') | **PASS** |
| S5 | no 'Cannot start another lab' error | **PASS** |
| S5 | exactly 5 lab containers, all running | **PASS** |
| S6 | stop.sh waits and times out (exit 1) instead of running concurrently | **PASS** |
| S6 | lab untouched while lock was held | **PASS** |
| S7 | reproduced: 0 containers, lock present | **PASS** |
| S7 | dashboard showed STOPPED before option 1 | **PASS** |
| S7 | dashboard header line is exactly 'Lab: shiva   Status: ● STOPPED' | **PASS** |
| S7 | dashboard header line is exactly 'Lab: shiva   Status: ● RUNNING (5/5)' | **PASS** |
| S7 | dashboard header has no leftover-lock explanation | **PASS** |
| S7 | start log still reports the stale-lock recovery | **PASS** |
| S7 | NO_COLOR output contains no ANSI escape sequences | **PASS** |
| S7 | dashboard option 1 'Completed successfully' | **PASS** |
| S7 | dashboard shows RUNNING (5/5) afterwards | **PASS** |
| S7 | no 'Cannot start another lab' error | **PASS** |
| S7 | stale lock backed up by dashboard run | **PASS** |
| S7 | all 5 nodes running | **PASS** |
| S7 | PC1 <-> PC2 ping after recovery | **PASS** |
| S7 | no lock backups inside the submission directory | **PASS** |
