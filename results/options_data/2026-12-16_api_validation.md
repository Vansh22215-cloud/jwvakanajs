# Live options capture - API VALIDATION 2026-12-16

Source: Kite `/quote` (read-only), parsed by `algo/optlab/snap.py`. Checks below are computed from the saved raw responses and the parsed records; PASS/FAIL thresholds are stated with each check.

## 1. Requested vs returned instruments

Snapshots: 21 (expected 375 for a full session); requested rows 3,633; returned 3,633 (100.0%). By kind: FUT 100.0%, IDX 100.0%, OPT 100.0%.
Instruments never returned: 0.

## 2. Contract identity (expiry, strike, CE/PE)

- Symbol ends with its CE/PE type: 100.0%; strike appears in the symbol: 100.0%; strike on the usual 50/100 step (informational): 100.0%; expiry on/after today: 100.0%.
- Expiries captured: BANKNIFTY: 2026-12-29, 2027-01-25; NIFTY: 2026-12-22, 2026-12-29
- Distinct strikes per index x expiry x type (21 per snapshot window; more if the window re-centred): BANKNIFTY 2026-12-29 CE 28, BANKNIFTY 2026-12-29 PE 28, BANKNIFTY 2027-01-25 CE 28, BANKNIFTY 2027-01-25 PE 28, NIFTY 2026-12-22 CE 25, NIFTY 2026-12-22 PE 25, NIFTY 2026-12-29 CE 25, NIFTY 2026-12-29 PE 25
- Lot sizes from the instrument file: BANKNIFTY [30], NIFTY [65]

## 3. Put-call parity sanity (exposes swapped CE/PE or wrong strikes)

Synthetic forward K + C_mid - P_mid at the ATM strike (near expiry) minus the near-month future LTP, same snapshot, in index points: NIFTY: median -42.65, p95 |diff| 47.70, n 21; BANKNIFTY: median -8.02, p95 |diff| 34.95, n 21. (The future can expire later than the weekly option, so a small carry difference is expected.)

## 4. Field availability for options (share of RETURNED rows where the field is missing)

| Bucket | n | last_price | bid | ask | volume | oi | exch_ts | last_trade_time | no bid | no ask | crossed | locked | LTP outside bid/ask |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| +-2..5 | 1,344 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 62.2% |
| +-6..10 | 1,680 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 64.8% |
| ATM+-1 | 504 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 57.3% |

## 5. Timestamps and freshness

Quote age = local response time (IST) - exchange `timestamp`; trade age = local time - `last_trade_time`. Negative ages mean the clocks disagree (reported, not corrected).

| Bucket | quote age median s | p95 | max | share > 60 s | trade age median s | p95 |
|---|---|---|---|---|---|---|
| +-2..5 | 1.3 | 23.3 | 46 | 0.0% | 4 | 1441 |
| +-6..10 | 1.3 | 25.3 | 50 | 0.0% | 14 | 5432 |
| ATM+-1 | 1.3 | 32.3 | 46 | 0.0% | 3 | 447 |

- Exchange timestamp unchanged from the previous snapshot (median over contracts): 0.0%.
- API latency per /quote call: median 0.31 s, max 1.09 s. Failed calls: 0.
- Snapshot spacing: median 60 s.

## 6. Volume and open interest

- Cumulative volume decreasing between snapshots (should be 0): 0.0% of steps.
- OI missing: 0.0%; OI exactly 0: 0.0% (a real value only for new contracts).

## 7. Parser cross-check (raw response re-parsed vs stored record)

Records compared: 3,633; mismatches in bid/ask/LTP/volume/OI: 0.

## 8. One raw option quote from the first saved response (verbatim)

```json
{
 "instrument_token": 15343362,
 "timestamp": "2026-12-16 09:20:19",
 "last_trade_time": "2026-12-16 09:20:04",
 "last_price": 1595.45,
 "last_quantity": 30,
 "buy_quantity": 3300,
 "sell_quantity": 6240,
 "volume": 330,
 "average_price": 1640.54,
 "oi": 38520,
 "oi_day_high": 38520,
 "oi_day_low": 38400,
 "net_change": 0,
 "lower_circuit_limit": 368.45,
 "upper_circuit_limit": 3302.65,
 "low_limit_price_protection": 955.3,
 "high_limit_price_protection": 2229.05,
 "reference_limit_price": 0,
 "indicative_close_price": 0,
 "indicative_settlement_price": 0,
 "total_imbalance_qty": 0,
 "ohlc": {
  "open": 1700,
  "high": 1700,
  "low": 1585,
  "close": 1835.55
 },
 "depth": {
  "buy": [
   {
    "price": 1587.05,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1587,
    "quantity": 90,
    "orders": 3
   },
   {
    "price": 1586.9,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1580,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1579.55,
    "quantity": 180,
    "orders": 1
   }
  ],
  "sell": [
   {
    "price": 1612.15,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1612.2,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1612.25,
    "quantity": 30,
    "orders": 1
   },
   {
    "price": 1612.3,
    "quantity": 60,
    "orders": 2
   },
   {
    "price": 1612.4,
    "quantity": 180,
    "orders": 6
   }
  ]
 }
}
```

## 9. Timing chain per run (IST)

Scheduled = window in config/optsnap.json (passed by the scheduled task); dispatched = workflow run created; runner start = first workflow step; first request = first /quote call; exchange = newest ATM+-1 exchange timestamp in that first response.

| Run | attempt | window | scheduled | dispatched | runner start | first request | exchange ts | sched->request (s) | request-exchange (s) | snapshots |
|---|---|---|---|---|---|---|---|---|---|---|
| 49713176949 | 1 | 09:19 | 09:19:00 | 09:19:25 | 09:19:33 | 09:20:20 | 09:20:20 | 81 | 0.7 | 3 |
| 49721370852 | 1 | 10:19 | 10:19:00 | 10:19:49 | 10:19:54 | 10:20:37 | 10:20:37 | 97 | 0.4 | 3 |
| 49729587505 | 1 | 11:19 | 11:19:00 | 11:19:33 | 11:19:40 | 11:20:21 | 11:20:21 | 81 | 0.5 | 3 |
| 49738233750 | 1 | 12:19 | 12:19:00 | 12:19:35 | 12:19:41 | 12:20:22 | 12:20:22 | 82 | 0.4 | 3 |
| 49747315621 | 1 | 13:19 | 13:19:00 | 13:19:49 | 13:19:55 | 13:20:38 | 13:20:38 | 99 | 0.6 | 3 |
| 49757324549 | 1 | 14:19 | 14:19:00 | 14:20:22 | 14:20:29 | 14:21:24 | 14:21:24 | 144 | 0.1 | 3 |
| 49768036633 | 1 | 15:19 | 15:19:00 | 15:19:26 | 15:19:32 | 15:20:11 | 15:20:11 | 71 | 0.2 | 3 |

## 10. Are the snapshots separate observations?

A snapshot counts as a NEW observation only if its raw payload differs from the previous snapshot AND at least half of the ATM+-1 quotes carry a newer exchange timestamp. Repeated identical responses are not counted.

| Snapshot | run | identical payload | ATM+-1 exch ts advanced | ATM+-1 any bid/ask/qty/LTP/vol/OI change | independent |
|---|---|---|---|---|---|
| 09:20:20 | 49713176949 | no | n/a | n/a | yes |
| 09:21:02 | 49713176949 | no | 100.0% | 100.0% | yes |
| 09:22:02 | 49713176949 | no | 100.0% | 100.0% | yes |
| 10:20:37 | 49721370852 | no | 100.0% | 100.0% | yes |
| 10:21:02 | 49721370852 | no | 100.0% | 100.0% | yes |
| 10:22:02 | 49721370852 | no | 100.0% | 100.0% | yes |
| 11:20:21 | 49729587505 | no | 100.0% | 100.0% | yes |
| 11:21:02 | 49729587505 | no | 100.0% | 100.0% | yes |
| 11:22:02 | 49729587505 | no | 100.0% | 100.0% | yes |
| 12:20:22 | 49738233750 | no | 100.0% | 100.0% | yes |
| 12:21:02 | 49738233750 | no | 100.0% | 100.0% | yes |
| 12:22:02 | 49738233750 | no | 100.0% | 100.0% | yes |
| 13:20:38 | 49747315621 | no | 100.0% | 100.0% | yes |
| 13:21:02 | 49747315621 | no | 83.3% | 83.3% | yes |
| 13:22:02 | 49747315621 | no | 100.0% | 100.0% | yes |
| 14:21:24 | 49757324549 | no | 100.0% | 100.0% | yes |
| 14:22:02 | 49757324549 | no | 95.8% | 95.8% | yes |
| 14:23:02 | 49757324549 | no | 100.0% | 100.0% | yes |
| 15:20:11 | 49768036633 | no | 100.0% | 100.0% | yes |
| 15:21:02 | 49768036633 | no | 100.0% | 100.0% | yes |
| 15:22:02 | 49768036633 | no | 100.0% | 100.0% | yes |

Independent snapshots: 21 of 21.

## 11. ATM +-10 selection: underlying, centre and strike interval

ATM = the listed strike (of THAT expiry) nearest the spot index LTP that centred the request; strikes are taken by position in that expiry's own listed strikes, so the interval is the one NSE lists for the expiry.

| Index | Expiry | listed interval near ATM | min strikes below / above | ATM = strike nearest the same-snapshot spot | max miss (strikes) | centring spot age (s, median) |
|---|---|---|---|---|---|---|
| BANKNIFTY | 2026-12-29 | [100.0] | 10 / 10 | 95.2% | 1 | 38 |
| BANKNIFTY | 2027-01-25 | [100.0] | 10 / 10 | 95.2% | 1 | 38 |
| NIFTY | 2026-12-22 | [50.0] | 10 / 10 | 85.7% | 1 | 38 |
| NIFTY | 2026-12-29 | [50.0] | 10 / 10 | 85.7% | 1 | 38 |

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

- Observation files: 7 (q_092020_r49713176949a1.parquet, q_102035_r49721370852a1.parquet, q_112020_r49729587505a1.parquet, q_122020_r49738233750a1.parquet, q_132037_r49747315621a1.parquet, q_142122_r49757324549a1.parquet, q_152010_r49768036633a1.parquet). File names carry the start time to the second, the run id and the attempt, and the writer refuses to overwrite an existing file.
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
