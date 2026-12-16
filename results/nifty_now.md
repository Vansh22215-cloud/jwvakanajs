📊 **NIFTY read 13:25** - 25,726.6 (-0.25% / -0.21 ATR from open)
State: **sideways** since 13:20 (before: volatility contraction)
Range used 0.70 of a normal day (ATR 311 pts) · -0.09 ATR from TWAP 25,755 · at 29% of today's range
Levels:
  last week's high 26,142 (+415) - untouched
  yesterday's high 26,050 (+324) - untouched
  30-min opening-range high 25,880 (+154) - untouched
  round 100 above the open 25,800 (+73) - break → fail
  yesterday's close 25,901 (+174) - untouched
  round 100 below the open 25,700 (-27) - sweep
  30-min opening-range low 25,737 (+10) - break → fail
  yesterday's low 25,815 (+89) - break → fail
  last week's low 25,550 (-177) - untouched
Today's events (tested history, futures, after costs):
  10:00 ENGULF_LEVEL BUY - n 2,582, reached 1R 45%, net 2023-26 -0.67R (-16 pts) → no tested edge
  10:20 OR15L_RETEST SELL - n 349, reached 1R 65%, net 2023-26 +0.04R (-3 pts) → no tested edge
  10:50 ENGULF_LEVEL SELL - n 2,596, reached 1R 45%, net 2023-26 -0.77R (-18 pts) → no tested edge
  11:40 COMPRESSION_BREAK SELL - n 1,855, reached 1R 42%, net 2023-26 -0.34R (-10 pts) → no tested edge
  12:25 DLX_SWEEP BUY - n 548, reached 1R 39%, net 2023-26 -1.06R (-20 pts) → no tested edge
  13:05 COMPRESSION_BREAK BUY - n 1,879, reached 1R 42%, net 2023-26 -0.34R (-12 pts) → no tested edge
P(day high already in) 85% · P(day low already in) 41% (model, out-of-sample AUC .85 - context, not a signal)
**Tested rules** (afternoon trend = best available, NOT independently validated: in-sample threshold, futures walk-forward 2023-26 t 2.2 on 34 trades, option prices model-based - results/trend_audit.md):
  Afternoon trend: not active today (only on expiry day / the day before).
**Decision: NO TRADE now** - nothing else in the engine has a tested edge after costs (results/nifty_engine.md).
