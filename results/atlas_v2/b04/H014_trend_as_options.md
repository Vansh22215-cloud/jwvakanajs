# H014 - live afternoon-trend rule traded as its option (SEMI-SYNTHETIC prices)

**1. Verdict: PARK-INCONCLUSIVE**  (pricer gate, index expiry/pre-expiry: NOT MET (no days-to-expiry split yet))

**2. Number that matters:** Rs +1,030 per trade after all costs, n = 142 (bootstrap 5/50/95 +590 / +1,025 / +1,501); halves n={'2019-2022': 92, '2023-2026': 50}, CI 2019-2022 +451..+1,693; 2023-2026 +376..+1,620; stress (1% spread, charges x1.5): +938

Expiry-day trades price from the PREVIOUS day's closing IV (the expiry-day close is ~intrinsic).

**3. What would make it wrong:** the measured repricing error on expiry/pre-expiry index minutes is larger than the per-trade edge, or the next 30 live trend signals average below 0.

**4. Cost drag:** charges = 6% of gross

**5. Sample:** 142 trades - enough for a verdict

| Index | n | mean net | win % | total | exits (stop / cap / 15:15) |
|---|---|---|---|---|---|
| BANKNIFTY | 91 | +1,158 | 41 | +105,336 | 2 / 46 / 43 |
| NIFTY | 35 | +784 | 37 | +27,432 | 1 / 21 / 13 |
| SENSEX | 16 | +839 | 44 | +13,430 | 0 / 7 / 9 |

| Days to expiry | n | mean net |
|---|---|---|
| 0 | 72 | +904 |
| 1 | 64 | +914 |
| 2 | 3 | +2,787 |
| 3 | 3 | +4,757 |

| Year | n | mean net |
|---|---|---|
| 2019 | 8 | +1,607 |
| 2020 | 48 | +580 |
| 2021 | 18 | +2,185 |
| 2022 | 18 | +942 |
| 2023 | 3 | -1,009 |
| 2024 | 22 | +897 |
| 2025 | 9 | +973 |
| 2026 | 16 | +1,485 |

Skipped signals: no previous-day anchor: 1

**6. Tested and rejected:** nothing - one pre-registered run (the futures version was rejected on 6 Dec, H001).