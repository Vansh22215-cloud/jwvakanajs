📊 **NIFTY read 10:25** - 25,927.0 (-0.24% / -0.17 ATR from open)
State: **sideways** since 10:20 (before: no clear state)
Range used 0.46 of a normal day (ATR 366 pts) · +0.01 ATR from TWAP 25,924 · at 29% of today's range
Levels:
  last week's high 26,142 (+215) - untouched
  yesterday's high 25,954 (+27) - break → retest
  30-min opening-range high 26,046 (+119) - untouched
  round 100 above the open 26,000 (+73) - untouched
  yesterday's close 25,922 (-5) - sweep
  round 100 below the open 25,900 (-27) - sweep
  30-min opening-range low 25,886 (-42) - sweep
  yesterday's low 25,550 (-377) - untouched
  last week's low 25,550 (-377) - untouched
Today's events (tested history, futures, after costs):
  09:30 PDH_RETEST SELL - n 99, reached 1R 68%, net 2023-26 -0.21R (-0 pts) → no tested edge
  09:30 R100D_SWEEP BUY - n 572, reached 1R 41%, net 2023-26 -0.90R (-19 pts) → no tested edge
  09:40 OR15L_BREAK SELL - n 1,242, reached 1R 45%, net 2023-26 -0.29R (-13 pts) → no tested edge
  09:45 OR15L_FAIL BUY - n 621, reached 1R 45%, net 2023-26 -0.28R (-15 pts) → no tested edge
  10:05 OR30L_SWEEP BUY - n 646, reached 1R 45%, net 2023-26 -0.78R (-16 pts) → no tested edge
  10:10 ENGULF_LEVEL BUY - n 2,582, reached 1R 45%, net 2023-26 -0.67R (-16 pts) → no tested edge
P(day high already in) 59% · P(day low already in) 19% (model, out-of-sample AUC .85 - context, not a signal)
**Tested rules** (afternoon trend = best available, NOT independently validated: in-sample threshold, futures walk-forward 2023-26 t 2.2 on 34 trades, option prices model-based - results/trend_audit.md):
  Afternoon trend: ACTIVE DAY. Now -0.24%, needs ±1.2% and the right side of TWAP at 13:30 → watch
**Decision: NO TRADE now** - nothing else in the engine has a tested edge after costs (results/nifty_engine.md).
