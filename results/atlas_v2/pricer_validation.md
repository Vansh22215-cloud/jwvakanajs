# Calibrated repricer vs real 1-minute option prices

IV implied from each contract's end-of-day price, held fixed, repriced every traded minute 10:15-15:15 from the real underlying path; on expiry day the IV comes from the previous captured day's close. Positive bias = model above the market.

| Underlying | Moneyness | Days to expiry | days | contracts | minutes | median abs error % | p90 abs error % | median bias % |
|---|---|---|---|---|---|---|---|---|
| NIFTY/SENSEX | ATM (<1%) | 2-5 days | 1 | 42 | 5935 | 8.5 | 20.3 | -1.6 |
| NIFTY/SENSEX | ATM (<1%) | 6+ days | 2 | 81 | 6921 | 3.5 | 11.6 | -0.6 |
| NIFTY/SENSEX | far (3-8%) | 6+ days | 2 | 7 | 180 | 7.7 | 14.8 | -7.0 |
| NIFTY/SENSEX | near (1-3%) | 2-5 days | 1 | 37 | 3734 | 7.5 | 23.3 | -6.5 |
| NIFTY/SENSEX | near (1-3%) | 6+ days | 2 | 98 | 6832 | 3.0 | 9.5 | -2.2 |
| stocks | ATM (<1%) | 6+ days | 2 | 116 | 10833 | 1.8 | 4.6 | -0.9 |
| stocks | far (3-8%) | 6+ days | 2 | 230 | 12369 | 2.5 | 5.9 | -1.1 |
| stocks | near (1-3%) | 6+ days | 2 | 255 | 17501 | 2.1 | 5.8 | -0.9 |

Acceptance for H013 (pre-registered): stocks, ATM and near buckets, median abs error <= 5% and |bias| <= 3%.