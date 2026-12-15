📊 **NIFTY read 14:25** - 25,943.8 (-0.28% / -0.22 ATR from open)
State: **no clear state** since 14:20 (before: volatility contraction)
Range used 0.70 of a normal day (ATR 338 pts) · +0.09 ATR from TWAP 25,913 · at 55% of today's range
Levels:
  last week's high 26,142 (+198) - untouched
  yesterday's high 26,046 (+103) - sweep
  30-min opening-range high 26,050 (+106) - untouched
  round 100 above the open 26,100 (+156) - untouched
  yesterday's close 25,932 (-12) - sweep
  round 100 below the open 26,000 (+56) - break
  30-min opening-range low 25,892 (-52) - break → retest
  yesterday's low 25,798 (-146) - untouched
  last week's low 25,550 (-394) - untouched
Today's events (tested history, futures, after costs):
  10:05 FVG_RETEST SELL - n 1,699, reached 1R 50%, net 2023-26 -0.63R (-12 pts) → no tested edge
  10:10 ENGULF_LEVEL SELL - n 2,596, reached 1R 45%, net 2023-26 -0.77R (-18 pts) → no tested edge
  12:20 COMPRESSION_BREAK BUY - n 1,879, reached 1R 42%, net 2023-26 -0.34R (-12 pts) → no tested edge
  13:15 INSIDE15 BUY - n 1,594, reached 1R 37%, net 2023-26 -0.28R (-10 pts) → no tested edge
  14:00 ENGULF_LEVEL BUY - n 2,582, reached 1R 45%, net 2023-26 -0.67R (-16 pts) → no tested edge
  14:15 COMPRESSION_BREAK SELL - n 1,855, reached 1R 42%, net 2023-26 -0.34R (-10 pts) → no tested edge
P(day high already in) 74% · P(day low already in) 74% (model, out-of-sample AUC .85 - context, not a signal)
**Tested rules** (afternoon trend = best available, NOT independently validated: in-sample threshold, futures walk-forward 2023-26 t 2.2 on 34 trades, option prices model-based - results/trend_audit.md):
  Afternoon trend: decided at 13:30 by the trend job (see its alert).
**Decision: NO TRADE now** - nothing else in the engine has a tested edge after costs (results/nifty_engine.md).
