📊 **NIFTY read 13:25** - 25,857.8 (-0.51% / -0.36 ATR from open)
State: **volatility contraction** since 13:20 (before: no clear state)
Range used 0.68 of a normal day (ATR 366 pts) · -0.08 ATR from TWAP 25,887 · at 24% of today's range
Levels:
  last week's high 26,142 (+284) - untouched
  yesterday's high 25,954 (+96) - break → retest
  30-min opening-range high 26,046 (+189) - untouched
  round 100 above the open 26,000 (+142) - untouched
  yesterday's close 25,922 (+64) - sweep
  round 100 below the open 25,900 (+42) - sweep
  30-min opening-range low 25,886 (+28) - sweep
  yesterday's low 25,550 (-308) - untouched
  last week's low 25,550 (-308) - untouched
Today's events (tested history, futures, after costs):
  09:40 OR15L_BREAK SELL - n 1,242, reached 1R 45%, net 2023-26 -0.29R (-13 pts) → no tested edge
  09:45 OR15L_FAIL BUY - n 621, reached 1R 45%, net 2023-26 -0.28R (-15 pts) → no tested edge
  10:05 OR30L_SWEEP BUY - n 646, reached 1R 45%, net 2023-26 -0.78R (-16 pts) → no tested edge
  10:10 ENGULF_LEVEL BUY - n 2,582, reached 1R 45%, net 2023-26 -0.67R (-16 pts) → no tested edge
  11:15 ENGULF_LEVEL SELL - n 2,596, reached 1R 45%, net 2023-26 -0.77R (-18 pts) → no tested edge
  12:50 FVG_RETEST BUY - n 1,524, reached 1R 49%, net 2023-26 -0.53R (-9 pts) → no tested edge
P(day high already in) 89% · P(day low already in) 33% (model, out-of-sample AUC .85 - context, not a signal)
**Tested rules** (afternoon trend = best available, NOT independently validated: in-sample threshold, futures walk-forward 2023-26 t 2.2 on 34 trades, option prices model-based - results/trend_audit.md):
  Afternoon trend: ACTIVE DAY. Now -0.51%, needs ±1.2% and the right side of TWAP at 13:30 → watch
**Decision: NO TRADE now** - nothing else in the engine has a tested edge after costs (results/nifty_engine.md).
