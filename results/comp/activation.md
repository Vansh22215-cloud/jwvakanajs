# Competition activation checks - 2026-12-14

Status before: **active** (start 2026-12-14)

| Check | Result | Detail |
|---|---|---|
| Minute snapshots 09:15-15:29 | PASS | 100.0% of 375 minutes (need 95%) |
| NIFTY spot quote in every snapshot | PASS | 376 rows, returned 100.0% |
| NIFTY near-the-money options two-sided | PASS | 100.0% of 7520 rows |
| NIFTY contract specs from the exchange list | PASS | lot [np.float64(65.0)], expiries ['2026-12-15', '2026-12-22'] |
| NIFTY engine fill = real ask depth + 1 tick | PASS | NFO:NIFTY26D1525800CE at 12:23:02: fill 110.2, expected 110.2 (ask 110.15) |
| SENSEX spot quote in every snapshot | PASS | 376 rows, returned 100.0% |
| SENSEX near-the-money options two-sided | PASS | 100.0% of 7520 rows |
| SENSEX contract specs from the exchange list | PASS | lot [np.float64(20.0)], expiries ['2026-12-17', '2026-12-24'] |
| SENSEX engine fill = real ask depth + 1 tick | PASS | BFO:SENSEX26D1784100CE at 12:23:02: fill 597.65, expected 597.65 (ask 597.6) |
| Claude decision log hash chain intact | PASS | intact |
| All 2 portfolios start at exactly Rs 25,271.35 | PASS |  |
| Separate ledgers (every fill belongs to its own trader) | PASS |  |
| Claude's checkpoint views hold only their own books | PASS |  |
| Restart: rebuilding from files gives identical books | PASS |  |
| Paper only: no order endpoint in the competition code | PASS |  |
