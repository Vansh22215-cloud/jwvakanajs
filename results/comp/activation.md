# Competition activation checks - 2026-12-16

Status before: **active** (start 2026-12-14)

| Check | Result | Detail |
|---|---|---|
| Minute snapshots 09:15-15:29 | PASS | 99.7% of 375 minutes (need 95%) |
| NIFTY spot quote in every snapshot | PASS | 375 rows, returned 100.0% |
| NIFTY near-the-money options two-sided | PASS | 100.0% of 7500 rows |
| NIFTY contract specs from the exchange list | PASS | lot [np.float64(65.0)], expiries ['2026-12-22', '2026-12-29'] |
| NIFTY engine fill = real ask depth + 1 tick | PASS | NFO:NIFTY26DEC25700CE at 12:22:02: fill 287.3, expected 287.3 (ask 287.25) |
| SENSEX spot quote in every snapshot | PASS | 375 rows, returned 100.0% |
| SENSEX near-the-money options two-sided | PASS | 100.0% of 7500 rows |
| SENSEX contract specs from the exchange list | PASS | lot [np.float64(20.0)], expiries ['2026-12-17', '2026-12-24'] |
| SENSEX engine fill = real ask depth + 1 tick | PASS | BFO:SENSEX26D2483700CE at 12:22:02: fill 809.8, expected 809.8 (ask 809.75) |
| Claude decision log hash chain intact | PASS | intact |
| All 2 portfolios start at exactly Rs 25,271.35 | PASS |  |
| Separate ledgers (every fill belongs to its own trader) | PASS |  |
| Claude's checkpoint views hold only their own books | PASS |  |
| Restart: rebuilding from files gives identical books | PASS |  |
| Paper only: no order endpoint in the competition code | PASS |  |
