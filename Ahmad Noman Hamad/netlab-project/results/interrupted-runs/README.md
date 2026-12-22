# Interrupted runs (not completed experiments)

These two silent-failure runs were started on 2026-11-28 and stopped before they finished. The link was cut and
then restored by the cleanup step, but the failover, recovery and "after" phases were not recorded, so there is no
`summary.json` and no valid outage value.

| Run | Probe records | State |
|---|---|---|
| `20261128-110925-silent` | 1799 | interrupted after the link was cut |
| `20261128-111058-silent` | 543 | interrupted after the link was cut |

They are kept only so that the raw data is complete. **They are not part of the 17 completed runs and are not used
in any result, table or figure.**
