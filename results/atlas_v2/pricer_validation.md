# Calibrated repricer vs real 1-minute option prices

IV implied from each contract's end-of-day price, held fixed, repriced every traded minute 10:15-15:15 from the real underlying path; on expiry day the IV comes from the previous captured day's close. Positive bias = model above the market.

| Underlying | Moneyness | Days to expiry | days | contracts | minutes | median abs error % | p90 abs error % | median bias % |
|---|---|---|---|---|---|---|---|---|
| NIFTY/SENSEX | ATM (<1%) | 1 day | 1 | 34 | 100 | 3.3 | 7.0 | -0.0 |
| NIFTY/SENSEX | ATM (<1%) | 6+ days | 3 | 74 | 589 | 1.6 | 4.2 | -0.2 |
| NIFTY/SENSEX | far (3-8%) | 6+ days | 3 | 5 | 43 | 0.8 | 2.2 | +0.6 |
| NIFTY/SENSEX | near (1-3%) | 1 day | 1 | 30 | 72 | 2.0 | 8.0 | +0.0 |
| NIFTY/SENSEX | near (1-3%) | 6+ days | 3 | 87 | 860 | 2.9 | 4.3 | +0.0 |
| stocks | ATM (<1%) | 6+ days | 3 | 79 | 411 | 0.4 | 1.8 | -0.0 |
| stocks | far (3-8%) | 6+ days | 3 | 216 | 3517 | 1.2 | 3.2 | -0.1 |
| stocks | near (1-3%) | 6+ days | 3 | 194 | 3166 | 1.1 | 2.8 | +0.0 |

Acceptance for H013 (pre-registered): stocks, ATM and near buckets, median abs error <= 5% and |bias| <= 3%.