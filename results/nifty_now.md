📊 **NIFTY read 11:25** - 25,881.3 (-0.41% / -0.29 ATR from open)
State: **sideways** since 11:25 (before: no clear state)
Range used 0.48 of a normal day (ATR 366 pts) · -0.08 ATR from TWAP 25,912 · at 6% of today's range
Levels:
  last week's high 26,142 (+261) - untouched
  yesterday's high 25,954 (+73) - break → retest
  30-min opening-range high 26,046 (+165) - untouched
  round 100 above the open 26,000 (+119) - untouched
  yesterday's close 25,922 (+40) - sweep
  round 100 below the open 25,900 (+19) - sweep
  30-min opening-range low 25,886 (+4) - sweep
  yesterday's low 25,550 (-331) - untouched
  last week's low 25,550 (-331) - untouched
Today's events (tested history, futures, after costs):
  09:30 R100D_SWEEP BUY - n 572, reached 1R 41%, net 2023-26 -0.90R (-19 pts) → no tested edge
  09:40 OR15L_BREAK SELL - n 1,242, reached 1R 45%, net 2023-26 -0.29R (-13 pts) → no tested edge
  09:45 OR15L_FAIL BUY - n 621, reached 1R 45%, net 2023-26 -0.28R (-15 pts) → no tested edge
  10:05 OR30L_SWEEP BUY - n 646, reached 1R 45%, net 2023-26 -0.78R (-16 pts) → no tested edge
  10:10 ENGULF_LEVEL BUY - n 2,582, reached 1R 45%, net 2023-26 -0.67R (-16 pts) → no tested edge
  11:15 ENGULF_LEVEL SELL - n 2,596, reached 1R 45%, net 2023-26 -0.77R (-18 pts) → no tested edge
P(day high already in) 83% · P(day low already in) 12% (model, out-of-sample AUC .85 - context, not a signal)
**Tested rules** (afternoon trend = best available, NOT independently validated: in-sample threshold, futures walk-forward 2023-26 t 2.2 on 34 trades, option prices model-based - results/trend_audit.md):
  Afternoon trend: ACTIVE DAY. Now -0.41%, needs ±1.2% and the right side of TWAP at 13:30 → watch
**Decision: NO TRADE now** - nothing else in the engine has a tested edge after costs (results/nifty_engine.md).
