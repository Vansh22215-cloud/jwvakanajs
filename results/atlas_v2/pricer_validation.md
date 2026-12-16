# Calibrated repricer vs real 1-minute option prices

IV implied from each contract's end-of-day price, held fixed, repriced every traded minute 10:15-15:15 from the real underlying path; on expiry day the IV comes from the previous captured day's close. Positive bias = model above the market.

| Underlying | Moneyness | Days to expiry | days | contracts | minutes | median abs error % | p90 abs error % | median bias % |
|---|---|---|---|---|---|---|---|---|
| NIFTY/SENSEX | ATM (<1%) | 1 day | 1 | 38 | 2893 | 2.8 | 8.8 | -1.6 |
| NIFTY/SENSEX | ATM (<1%) | 6+ days | 3 | 81 | 5691 | 2.1 | 4.5 | -0.5 |
| NIFTY/SENSEX | far (3-8%) | 6+ days | 3 | 7 | 306 | 0.8 | 3.6 | +0.6 |
| NIFTY/SENSEX | near (1-3%) | 1 day | 1 | 32 | 2059 | 3.4 | 16.7 | -0.6 |
| NIFTY/SENSEX | near (1-3%) | 6+ days | 3 | 101 | 6383 | 2.9 | 4.3 | -0.9 |
| stocks | ATM (<1%) | 6+ days | 3 | 101 | 5702 | 1.3 | 3.9 | -0.1 |
| stocks | far (3-8%) | 6+ days | 3 | 265 | 9522 | 2.3 | 5.1 | -0.5 |
| stocks | near (1-3%) | 6+ days | 3 | 268 | 11645 | 2.0 | 4.9 | -0.7 |

Acceptance for H013 (pre-registered): stocks, ATM and near buckets, median abs error <= 5% and |bias| <= 3%.