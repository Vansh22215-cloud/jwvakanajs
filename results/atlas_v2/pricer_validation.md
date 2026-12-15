# Calibrated repricer vs real 1-minute option prices

IV implied from each contract's end-of-day price, held fixed, repriced every traded minute 10:15-15:15 from the real underlying path; on expiry day the IV comes from the previous captured day's close. Positive bias = model above the market.

| Underlying | Moneyness | Days to expiry | days | contracts | minutes | median abs error % | p90 abs error % | median bias % |
|---|---|---|---|---|---|---|---|---|
| NIFTY/SENSEX | ATM (<1%) | 6+ days | 2 | 21 | 430 | 3.3 | 6.9 | -0.5 |
| NIFTY/SENSEX | far (3-8%) | 6+ days | 2 | 3 | 37 | 1.2 | 2.8 | +1.0 |
| NIFTY/SENSEX | near (1-3%) | 6+ days | 2 | 32 | 702 | 3.6 | 5.2 | -0.9 |
| stocks | ATM (<1%) | 6+ days | 2 | 3 | 153 | 2.6 | 4.2 | +1.3 |
| stocks | far (3-8%) | 6+ days | 2 | 101 | 3180 | 2.2 | 4.6 | -0.7 |
| stocks | near (1-3%) | 6+ days | 2 | 55 | 2737 | 3.0 | 5.7 | -1.2 |

Acceptance for H013 (pre-registered): stocks, ATM and near buckets, median abs error <= 5% and |bias| <= 3%.