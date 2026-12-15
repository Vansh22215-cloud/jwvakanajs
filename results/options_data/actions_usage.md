# GitHub Actions minutes (measured)

Billing: each job rounded up to a whole minute (private repository). Allowance assumed 2,000 min/month (GitHub Free; the plan is not readable with this token - set config/optsnap.json 'actions_allowance' if it differs). WARN > 70%, ALERT > 90% of the allowance.

PUBLIC REPOSITORY (since 7 Dec 2026): GitHub-hosted standard runners are free and unlimited - the minutes below are measured for information only and are not billed.

**Status: OK**

- Used this calendar month: **5,831** min.
- Recurring live + telegram + login: 63 min per trading day (median, last 10 trading days); optsnap: 23 min per session (measured).
- Trading days left this month: 11. Projected month end: **6,777** with optsnap, 6,524 without (339% / 326% of 2,000).
- A normal full month (no research runs): 1,806 min = 90% of 2,000 (live system alone 1,323).

## This month by workflow

| Workflow | runs | billed minutes |
|---|---|---|
| compfeed | 42 | 2,443 |
| stocks | 21 | 1,354 |
| atlas | 55 | 719 |
| live | 129 | 421 |
| live stocksloop | 2 | 279 |
| telegram | 39 | 233 |
| ci | 81 | 181 |
| optsnap | 52 | 143 |
| live stockslive | 4 | 12 |
| live trend | 2 | 12 |
| live demandstocks | 4 | 12 |
| live closecap | 2 | 10 |
| opthist | 5 | 5 |
| CodeQL Advanced | 1 | 3 |
| live stocks-2026-12-15 | 1 | 3 |
| encrypt-data | 1 | 1 |

Largest one-off research runs this month: stocks 04 Dec 19:09 UTC 1,102 min, compfeed 11 Dec 02:55 UTC 341 min, compfeed 10 Dec 03:02 UTC 341 min, compfeed 14 Dec 03:16 UTC 340 min, compfeed 08 Dec 04:28 UTC 333 min.

## Recurring minutes per trading day

| Day (IST) | live | optsnap | telegram | total |
|---|---|---|---|---|
| 2026-12-02 | 57 | 0 | 45 | 102 |
| 2026-12-03 | 46 | 0 | 28 | 74 |
| 2026-12-04 | 50 | 0 | 21 | 71 |
| 2026-12-07 | 14 | 7 | 2 | 23 |
| 2026-12-08 | 61 | 20 | 46 | 127 |
| 2026-12-09 | 64 | 23 | 5 | 92 |
| 2026-12-10 | 53 | 23 | 4 | 80 |
| 2026-12-11 | 53 | 23 | 3 | 79 |
| 2026-12-14 | 0 | 24 | 16 | 40 |
| 2026-12-15 | 0 | 22 | 44 | 66 |
