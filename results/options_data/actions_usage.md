# GitHub Actions minutes (measured)

Billing: each job rounded up to a whole minute (private repository). Allowance assumed 2,000 min/month (GitHub Free; the plan is not readable with this token - set config/optsnap.json 'actions_allowance' if it differs). WARN > 70%, ALERT > 90% of the allowance.

PUBLIC REPOSITORY (since 7 Dec 2026): GitHub-hosted standard runners are free and unlimited - the minutes below are measured for information only and are not billed.

**Status: OK**

- Used this calendar month: **6,518** min.
- Recurring live + telegram + login: 56 min per trading day (median, last 10 trading days); optsnap: 23 min per session (measured).
- Trading days left this month: 10. Projected month end: **7,313** with optsnap, 7,083 without (366% / 354% of 2,000).
- A normal full month (no research runs): 1,670 min = 83% of 2,000 (live system alone 1,186).

## This month by workflow

| Workflow | runs | billed minutes |
|---|---|---|
| compfeed | 48 | 2,835 |
| stocks | 21 | 1,354 |
| atlas | 60 | 736 |
| live stocksloop | 3 | 426 |
| live | 129 | 421 |
| telegram | 43 | 268 |
| ci | 91 | 212 |
| optsnap | 67 | 182 |
| live stockslive | 6 | 19 |
| live demandstocks | 6 | 19 |
| live trend | 3 | 18 |
| live closecap | 3 | 16 |
| opthist | 5 | 5 |
| CodeQL Advanced | 1 | 3 |
| live stocks-2026-12-15 | 1 | 3 |
| encrypt-data | 1 | 1 |

Largest one-off research runs this month: stocks 04 Dec 19:09 UTC 1,102 min, compfeed 11 Dec 02:55 UTC 341 min, compfeed 10 Dec 03:02 UTC 341 min, compfeed 16 Dec 03:33 UTC 341 min, compfeed 14 Dec 03:16 UTC 340 min.

## Recurring minutes per trading day

| Day (IST) | live | optsnap | telegram | total |
|---|---|---|---|---|
| 2026-12-03 | 46 | 0 | 28 | 74 |
| 2026-12-04 | 50 | 0 | 21 | 71 |
| 2026-12-07 | 14 | 7 | 2 | 23 |
| 2026-12-08 | 61 | 20 | 46 | 127 |
| 2026-12-09 | 64 | 23 | 5 | 92 |
| 2026-12-10 | 53 | 23 | 4 | 80 |
| 2026-12-11 | 53 | 23 | 3 | 79 |
| 2026-12-14 | 0 | 24 | 16 | 40 |
| 2026-12-15 | 0 | 37 | 44 | 81 |
| 2026-12-16 | 0 | 24 | 35 | 59 |
