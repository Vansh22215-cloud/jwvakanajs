# Live options capture - API VALIDATION 2026-12-15

Source: Kite `/quote` (read-only), parsed by `algo/optlab/snap.py`. Checks below are computed from the saved raw responses and the parsed records; PASS/FAIL thresholds are stated with each check.

## 1. Requested vs returned instruments

Snapshots: 18 (expected 375 for a full session); requested rows 3,114; returned 3,114 (100.0%). By kind: FUT 100.0%, IDX 100.0%, OPT 100.0%.
Instruments never returned: 0.

## 2. Contract identity (expiry, strike, CE/PE)

- Symbol ends with its CE/PE type: 100.0%; strike appears in the symbol: 100.0%; strike on the usual 50/100 step (informational): 100.0%; expiry on/after today: 100.0%.
- Expiries captured: BANKNIFTY: 2026-12-29, 2027-01-25; NIFTY: 2026-12-15, 2026-12-22
- Distinct strikes per index x expiry x type (21 per snapshot window; more if the window re-centred): BANKNIFTY 2026-12-29 CE 23, BANKNIFTY 2026-12-29 PE 23, BANKNIFTY 2027-01-25 CE 23, BANKNIFTY 2027-01-25 PE 23, NIFTY 2026-12-15 CE 24, NIFTY 2026-12-15 PE 24, NIFTY 2026-12-22 CE 24, NIFTY 2026-12-22 PE 24
- Lot sizes from the instrument file: BANKNIFTY [30], NIFTY [65]

## 3. Put-call parity sanity (exposes swapped CE/PE or wrong strikes)

Synthetic forward K + C_mid - P_mid at the ATM strike (near expiry) minus the near-month future LTP, same snapshot, in index points: NIFTY: median -65.40, p95 |diff| 99.81, n 18; BANKNIFTY: median -16.57, p95 |diff| 38.63, n 18. (The future can expire later than the weekly option, so a small carry difference is expected.)

## 4. Field availability for options (share of RETURNED rows where the field is missing)

| Bucket | n | last_price | bid | ask | volume | oi | exch_ts | last_trade_time | no bid | no ask | crossed | locked | LTP outside bid/ask |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| +-2..5 | 1,152 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 55.0% |
| +-6..10 | 1,440 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 58.3% |
| ATM+-1 | 432 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 53.0% |

## 5. Timestamps and freshness

Quote age = local response time (IST) - exchange `timestamp`; trade age = local time - `last_trade_time`. Negative ages mean the clocks disagree (reported, not corrected).

| Bucket | quote age median s | p95 | max | share > 60 s | trade age median s | p95 |
|---|---|---|---|---|---|---|
| +-2..5 | 1.3 | 34.2 | 45 | 0.0% | 3 | 2126 |
| +-6..10 | 1.3 | 35.2 | 85 | 0.3% | 9 | 6305 |
| ATM+-1 | 1.3 | 33.3 | 45 | 0.0% | 2 | 665 |

- Exchange timestamp unchanged from the previous snapshot (median over contracts): 0.0%.
- API latency per /quote call: median 0.30 s, max 0.72 s. Failed calls: 0.
- Snapshot spacing: median 60 s.

## 6. Volume and open interest

- Cumulative volume decreasing between snapshots (should be 0): 0.0% of steps.
- OI missing: 0.0%; OI exactly 0: 0.0% (a real value only for new contracts).

## 7. Parser cross-check (raw response re-parsed vs stored record)

Records compared: 3,114; mismatches in bid/ask/LTP/volume/OI: 0.

## 8. One raw option quote from the first saved response (verbatim)

```json
{
 "instrument_token": 15344898,
 "timestamp": "2026-12-15 10:21:09",
 "last_trade_time": "2026-12-15 10:20:44",
 "last_price": 1627.8,
 "last_quantity": 30,
 "buy_quantity": 3390,
 "sell_quantity": 6300,
 "volume": 2820,
 "average_price": 1849.68,
 "oi": 52140,
 "oi_day_high": 52920,
 "oi_day_low": 51900,
 "net_change": 0,
 "lower_circuit_limit": 153.7,
 "upper_circuit_limit": 3896.15,
 "low_limit_price_protection": 977.35,
 "high_limit_price_protection": 2280.5,
 "reference_limit_price": 0,
 "indicative_close_price": 0,
 "indicative_settlement_price": 0,
 "total_imbalance_qty": 0,
 "ohlc": {
  "open": 1699.45,
  "high": 1940,
  "low": 1550,
  "close": 1594.25
 },
 "depth": {
  "buy": [
   {
    "price": 1584.9,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1584.85,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1584.8,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1579.4,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1578.55,
    "quantity": 120,
    "orders": 2
   }
  ],
  "sell": [
   {
    "price": 1604,
    "quantity": 510,
    "orders": 3
   },
   {
    "price": 1604.05,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1604.1,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1604.15,
    "quantity": 60,
    "orders": 2
   },
   {
    "price": 1604.3,
    "quantity": 30,
    "orders": 1
   }
  ]
 }
}
```

## 9. Timing chain per run (IST)

Scheduled = window in config/optsnap.json (passed by the scheduled task); dispatched = workflow run created; runner start = first workflow step; first request = first /quote call; exchange = newest ATM+-1 exchange timestamp in that first response.

| Run | attempt | window | scheduled | dispatched | runner start | first request | exchange ts | sched->request (s) | request-exchange (s) | snapshots |
|---|---|---|---|---|---|---|---|---|---|---|
| 49466183130 | 1 | 10:19 | 10:19:00 | 10:20:21 | 10:20:27 | 10:21:10 | 10:21:10 | 130 | 0.2 | 3 |
| 49474113337 | 1 | 11:19 | 11:19:00 | 11:19:32 | 11:19:38 | 11:20:27 | 11:20:27 | 87 | 0.4 | 3 |
| 49482548663 | 1 | 12:19 | 12:19:00 | 12:19:41 | 12:19:49 | 12:20:33 | 12:20:33 | 93 | 0.4 | 3 |
| 49491527441 | 1 | 13:19 | 13:19:00 | 13:19:52 | 13:20:00 | 13:20:40 | 13:20:40 | 101 | 0.9 | 3 |
| 49501210904 | 1 | 14:19 | 14:19:00 | 14:19:32 | 14:19:39 | 14:20:24 | 14:20:24 | 84 | 0.4 | 3 |
| 49511805713 | 1 | 15:19 | 15:19:00 | 15:19:31 | 15:19:37 | 15:20:14 | 15:20:14 | 74 | 0.1 | 3 |

## 10. Are the snapshots separate observations?

A snapshot counts as a NEW observation only if its raw payload differs from the previous snapshot AND at least half of the ATM+-1 quotes carry a newer exchange timestamp. Repeated identical responses are not counted.

| Snapshot | run | identical payload | ATM+-1 exch ts advanced | ATM+-1 any bid/ask/qty/LTP/vol/OI change | independent |
|---|---|---|---|---|---|
| 10:21:10 | 49466183130 | no | n/a | n/a | yes |
| 10:22:02 | 49466183130 | no | 100.0% | 100.0% | yes |
| 10:23:02 | 49466183130 | no | 100.0% | 100.0% | yes |
| 11:20:27 | 49474113337 | no | 100.0% | 100.0% | yes |
| 11:21:02 | 49474113337 | no | 100.0% | 100.0% | yes |
| 11:22:02 | 49474113337 | no | 100.0% | 100.0% | yes |
| 12:20:33 | 49482548663 | no | 100.0% | 100.0% | yes |
| 12:21:02 | 49482548663 | no | 100.0% | 100.0% | yes |
| 12:22:02 | 49482548663 | no | 100.0% | 100.0% | yes |
| 13:20:40 | 49491527441 | no | 100.0% | 100.0% | yes |
| 13:21:02 | 49491527441 | no | 100.0% | 100.0% | yes |
| 13:22:02 | 49491527441 | no | 100.0% | 100.0% | yes |
| 14:20:24 | 49501210904 | no | 100.0% | 100.0% | yes |
| 14:21:02 | 49501210904 | no | 100.0% | 100.0% | yes |
| 14:22:02 | 49501210904 | no | 100.0% | 100.0% | yes |
| 15:20:14 | 49511805713 | no | 100.0% | 100.0% | yes |
| 15:21:02 | 49511805713 | no | 100.0% | 100.0% | yes |
| 15:22:02 | 49511805713 | no | 100.0% | 95.8% | yes |

Independent snapshots: 18 of 18.

## 11. ATM +-10 selection: underlying, centre and strike interval

ATM = the listed strike (of THAT expiry) nearest the spot index LTP that centred the request; strikes are taken by position in that expiry's own listed strikes, so the interval is the one NSE lists for the expiry.

| Index | Expiry | listed interval near ATM | min strikes below / above | ATM = strike nearest the same-snapshot spot | max miss (strikes) | centring spot age (s, median) |
|---|---|---|---|---|---|---|
| BANKNIFTY | 2026-12-29 | [100.0] | 10 / 10 | 100.0% | 0 | 36 |
| BANKNIFTY | 2027-01-25 | [100.0] | 10 / 10 | 100.0% | 0 | 36 |
| NIFTY | 2026-12-15 | [50.0] | 10 / 10 | 100.0% | 0 | 36 |
| NIFTY | 2026-12-22 | [50.0] | 10 / 10 | 100.0% | 0 | 36 |

## 12. Can one complete lot be filled at the displayed prices?

Best-only = level-1 quantity >= 1 lot. 5-level = the 5 displayed levels add up to >= 1 lot (fill price = walk of the book; NaN otherwise). Displayed depth can change before an order arrives - this is an upper bound.

| Index | Expiry | Bucket | rows | BUY: best >= 1 lot | BUY: 5 levels >= 1 lot | SELL: best >= 1 lot | SELL: 5 levels >= 1 lot | median extra cost vs best, buy / sell (Rs/unit) |
|---|---|---|---|---|---|---|---|---|
| BANKNIFTY | near | +-2..5 | 288 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| BANKNIFTY | near | +-6..10 | 360 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| BANKNIFTY | near | ATM+-1 | 108 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| BANKNIFTY | next | +-2..5 | 288 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| BANKNIFTY | next | +-6..10 | 360 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| BANKNIFTY | next | ATM+-1 | 108 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| NIFTY | near | +-2..5 | 288 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| NIFTY | near | +-6..10 | 360 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| NIFTY | near | ATM+-1 | 108 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| NIFTY | next | +-2..5 | 288 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| NIFTY | next | +-6..10 | 360 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| NIFTY | next | ATM+-1 | 108 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |

## 13. Retries and duplicates

- Observation files: 6 (q_102109_r49466183130a1.parquet, q_112026_r49474113337a1.parquet, q_122032_r49482548663a1.parquet, q_132039_r49491527441a1.parquet, q_142023_r49501210904a1.parquet, q_152013_r49511805713a1.parquet). File names carry the start time to the second, the run id and the attempt, and the writer refuses to overwrite an existing file.
- Duplicate records (same run, snapshot and instrument): 0.
- 15-minute blocks served by more than one run (retry / double dispatch): 0.

## 14. What this dataset can and cannot reconstruct

- Underlying (NIFTY/BANKNIFTY/VIX) 1-minute candles: every minute of the session (history download).
- Option TRADE candles (15:36 capture): last-trade OHLCV + OI every minute for +-15 strikes - trades, NOT quotes.
- Option BID/ASK and depth: ONLY at the 7 windows x 3 snapshots. Between windows there is NO executable price; it cannot be reconstructed from trades, the underlying, or a model. Any later test must enter and exit inside windows.

## Checks

| Check | Result |
|---|---|
| every requested instrument returned in >= 99% of rows | PASS |
| CE/PE, strike and expiry consistent with the tradingsymbol (100%) | PASS |
| parity forward within 0.5% of the future (median) | PASS |
| ATM+-1: bid and ask present in >= 95% of rows | PASS |
| crossed quotes < 1% of rows | PASS |
| ATM median quote age <= 60 s | PASS |
| volume never decreases | PASS |
| parser matches raw responses | PASS |
| every run starts its first request within 5 min of the scheduled window | PASS |
| no repeated identical responses counted as observations | PASS |
| 10 strikes listed below and above ATM for every expiry | PASS |
| ATM within 1 strike of the same-snapshot spot | PASS |
| ATM+-1: one lot fillable within displayed depth on both sides in >= 95% of rows | PASS |
| no duplicate records; no window served twice | PASS |
