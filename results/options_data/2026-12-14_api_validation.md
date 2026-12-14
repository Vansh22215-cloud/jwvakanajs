# Live options capture - API VALIDATION 2026-12-14

Source: Kite `/quote` (read-only), parsed by `algo/optlab/snap.py`. Checks below are computed from the saved raw responses and the parsed records; PASS/FAIL thresholds are stated with each check.

## 1. Requested vs returned instruments

Snapshots: 21 (expected 375 for a full session); requested rows 3,633; returned 3,633 (100.0%). By kind: FUT 100.0%, IDX 100.0%, OPT 100.0%.
Instruments never returned: 0.

## 2. Contract identity (expiry, strike, CE/PE)

- Symbol ends with its CE/PE type: 100.0%; strike appears in the symbol: 100.0%; strike on the usual 50/100 step (informational): 100.0%; expiry on/after today: 100.0%.
- Expiries captured: BANKNIFTY: 2026-12-29, 2027-01-25; NIFTY: 2026-12-15, 2026-12-22
- Distinct strikes per index x expiry x type (21 per snapshot window; more if the window re-centred): BANKNIFTY 2026-12-29 CE 25, BANKNIFTY 2026-12-29 PE 25, BANKNIFTY 2027-01-25 CE 25, BANKNIFTY 2027-01-25 PE 25, NIFTY 2026-12-15 CE 24, NIFTY 2026-12-15 PE 24, NIFTY 2026-12-22 CE 24, NIFTY 2026-12-22 PE 24
- Lot sizes from the instrument file: BANKNIFTY [30], NIFTY [65]

## 3. Put-call parity sanity (exposes swapped CE/PE or wrong strikes)

Synthetic forward K + C_mid - P_mid at the ATM strike (near expiry) minus the near-month future LTP, same snapshot, in index points: NIFTY: median -64.27, p95 |diff| 77.08, n 21; BANKNIFTY: median -13.75, p95 |diff| 34.70, n 21. (The future can expire later than the weekly option, so a small carry difference is expected.)

## 4. Field availability for options (share of RETURNED rows where the field is missing)

| Bucket | n | last_price | bid | ask | volume | oi | exch_ts | last_trade_time | no bid | no ask | crossed | locked | LTP outside bid/ask |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| +-2..5 | 1,344 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 56.0% |
| +-6..10 | 1,680 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 60.2% |
| ATM+-1 | 504 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 53.0% |

## 5. Timestamps and freshness

Quote age = local response time (IST) - exchange `timestamp`; trade age = local time - `last_trade_time`. Negative ages mean the clocks disagree (reported, not corrected).

| Bucket | quote age median s | p95 | max | share > 60 s | trade age median s | p95 |
|---|---|---|---|---|---|---|
| +-2..5 | 1.3 | 28.3 | 50 | 0.0% | 4 | 2562 |
| +-6..10 | 1.6 | 29.0 | 182 | 0.5% | 12 | 7407 |
| ATM+-1 | 1.3 | 19.6 | 48 | 0.0% | 3 | 350 |

- Exchange timestamp unchanged from the previous snapshot (median over contracts): 0.0%.
- API latency per /quote call: median 0.33 s, max 0.61 s. Failed calls: 0.
- Snapshot spacing: median 60 s.

## 6. Volume and open interest

- Cumulative volume decreasing between snapshots (should be 0): 0.0% of steps.
- OI missing: 0.0%; OI exactly 0: 0.0% (a real value only for new contracts).

## 7. Parser cross-check (raw response re-parsed vs stored record)

Records compared: 3,633; mismatches in bid/ask/LTP/volume/OI: 0.

## 8. One raw option quote from the first saved response (verbatim)

```json
{
 "instrument_token": 15345410,
 "timestamp": "2026-12-14 09:20:24",
 "last_trade_time": "2026-12-14 09:20:04",
 "last_price": 1683.75,
 "last_quantity": 30,
 "buy_quantity": 3390,
 "sell_quantity": 6180,
 "volume": 690,
 "average_price": 1717.99,
 "oi": 63510,
 "oi_day_high": 63540,
 "oi_day_low": 63480,
 "net_change": 0,
 "lower_circuit_limit": 369.5,
 "upper_circuit_limit": 3280,
 "low_limit_price_protection": 1036.2,
 "high_limit_price_protection": 2417.8,
 "reference_limit_price": 0,
 "indicative_close_price": 0,
 "indicative_settlement_price": 0,
 "total_imbalance_qty": 0,
 "ohlc": {
  "open": 1824.75,
  "high": 1824.75,
  "low": 1681.55,
  "close": 1824.75
 },
 "depth": {
  "buy": [
   {
    "price": 1687.5,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1687.45,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1687.4,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1682.75,
    "quantity": 180,
    "orders": 1
   },
   {
    "price": 1659.95,
    "quantity": 60,
    "orders": 1
   }
  ],
  "sell": [
   {
    "price": 1709.5,
    "quantity": 60,
    "orders": 2
   },
   {
    "price": 1709.55,
    "quantity": 60,
    "orders": 2
   },
   {
    "price": 1709.6,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1709.8,
    "quantity": 120,
    "orders": 1
   },
   {
    "price": 1715,
    "quantity": 60,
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
| 49207984790 | 1 | 09:19 | 09:19:00 | 09:19:33 | 09:19:39 | 09:20:25 | 09:20:25 | 86 | 0.6 | 3 |
| 49214974068 | 1 | 10:19 | 10:19:00 | 10:19:32 | 10:19:38 | 10:20:25 | 10:20:25 | 85 | 0.3 | 3 |
| 49222305934 | 1 | 11:19 | 11:19:00 | 11:19:28 | 11:19:33 | 11:20:15 | 11:20:15 | 75 | 0.1 | 3 |
| 49230150559 | 1 | 12:19 | 12:19:00 | 12:19:50 | 12:19:55 | 12:20:29 | 12:20:30 | 90 | -0.1 | 3 |
| 49238538937 | 1 | 13:19 | 13:19:00 | 13:19:41 | 13:19:46 | 13:20:27 | 13:20:27 | 87 | 0.2 | 3 |
| 49247830631 | 1 | 14:19 | 14:19:00 | 14:19:23 | 14:19:30 | 14:20:13 | 14:20:13 | 74 | 0.6 | 3 |
| 49258300878 | 1 | 15:19 | 15:19:00 | 15:19:31 | 15:19:36 | 15:20:15 | 15:20:15 | 75 | 0.5 | 3 |

## 10. Are the snapshots separate observations?

A snapshot counts as a NEW observation only if its raw payload differs from the previous snapshot AND at least half of the ATM+-1 quotes carry a newer exchange timestamp. Repeated identical responses are not counted.

| Snapshot | run | identical payload | ATM+-1 exch ts advanced | ATM+-1 any bid/ask/qty/LTP/vol/OI change | independent |
|---|---|---|---|---|---|
| 09:20:25 | 49207984790 | no | n/a | n/a | yes |
| 09:21:02 | 49207984790 | no | 100.0% | 95.8% | yes |
| 09:22:02 | 49207984790 | no | 100.0% | 100.0% | yes |
| 10:20:25 | 49214974068 | no | 100.0% | 100.0% | yes |
| 10:21:02 | 49214974068 | no | 91.7% | 91.7% | yes |
| 10:22:02 | 49214974068 | no | 100.0% | 100.0% | yes |
| 11:20:15 | 49222305934 | no | 100.0% | 100.0% | yes |
| 11:21:02 | 49222305934 | no | 100.0% | 100.0% | yes |
| 11:22:02 | 49222305934 | no | 100.0% | 100.0% | yes |
| 12:20:29 | 49230150559 | no | 100.0% | 100.0% | yes |
| 12:21:02 | 49230150559 | no | 91.7% | 87.5% | yes |
| 12:22:02 | 49230150559 | no | 100.0% | 100.0% | yes |
| 13:20:27 | 49238538937 | no | 100.0% | 100.0% | yes |
| 13:21:02 | 49238538937 | no | 100.0% | 100.0% | yes |
| 13:22:02 | 49238538937 | no | 100.0% | 100.0% | yes |
| 14:20:13 | 49247830631 | no | 100.0% | 100.0% | yes |
| 14:21:02 | 49247830631 | no | 100.0% | 100.0% | yes |
| 14:22:02 | 49247830631 | no | 100.0% | 100.0% | yes |
| 15:20:15 | 49258300878 | no | 100.0% | 100.0% | yes |
| 15:21:02 | 49258300878 | no | 100.0% | 100.0% | yes |
| 15:22:02 | 49258300878 | no | 100.0% | 100.0% | yes |

Independent snapshots: 21 of 21.

## 11. ATM +-10 selection: underlying, centre and strike interval

ATM = the listed strike (of THAT expiry) nearest the spot index LTP that centred the request; strikes are taken by position in that expiry's own listed strikes, so the interval is the one NSE lists for the expiry.

| Index | Expiry | listed interval near ATM | min strikes below / above | ATM = strike nearest the same-snapshot spot | max miss (strikes) | centring spot age (s, median) |
|---|---|---|---|---|---|---|
| BANKNIFTY | 2026-12-29 | [100.0] | 10 / 10 | 85.7% | 1 | 36 |
| BANKNIFTY | 2027-01-25 | [100.0] | 10 / 10 | 85.7% | 1 | 36 |
| NIFTY | 2026-12-15 | [50.0] | 10 / 10 | 90.5% | 1 | 36 |
| NIFTY | 2026-12-22 | [50.0] | 10 / 10 | 90.5% | 1 | 36 |

## 12. Can one complete lot be filled at the displayed prices?

Best-only = level-1 quantity >= 1 lot. 5-level = the 5 displayed levels add up to >= 1 lot (fill price = walk of the book; NaN otherwise). Displayed depth can change before an order arrives - this is an upper bound.

| Index | Expiry | Bucket | rows | BUY: best >= 1 lot | BUY: 5 levels >= 1 lot | SELL: best >= 1 lot | SELL: 5 levels >= 1 lot | median extra cost vs best, buy / sell (Rs/unit) |
|---|---|---|---|---|---|---|---|---|
| BANKNIFTY | near | +-2..5 | 336 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| BANKNIFTY | near | +-6..10 | 420 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| BANKNIFTY | near | ATM+-1 | 126 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| BANKNIFTY | next | +-2..5 | 336 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| BANKNIFTY | next | +-6..10 | 420 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| BANKNIFTY | next | ATM+-1 | 126 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| NIFTY | near | +-2..5 | 336 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| NIFTY | near | +-6..10 | 420 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| NIFTY | near | ATM+-1 | 126 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| NIFTY | next | +-2..5 | 336 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| NIFTY | next | +-6..10 | 420 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |
| NIFTY | next | ATM+-1 | 126 | 100.0% | 100.0% | 100.0% | 100.0% | 0.00 / 0.00 |

## 13. Retries and duplicates

- Observation files: 7 (q_092024_r49207984790a1.parquet, q_102023_r49214974068a1.parquet, q_112014_r49222305934a1.parquet, q_122028_r49230150559a1.parquet, q_132026_r49238538937a1.parquet, q_142012_r49247830631a1.parquet, q_152014_r49258300878a1.parquet). File names carry the start time to the second, the run id and the attempt, and the writer refuses to overwrite an existing file.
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
