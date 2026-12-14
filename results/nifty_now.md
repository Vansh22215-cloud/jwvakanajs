📊 **NIFTY read 14:25** - 25,846.5 (-0.55% / -0.39 ATR from open)
State: **sideways** since 14:20 (before: strong bearish trend)
Range used 0.68 of a normal day (ATR 366 pts) · -0.10 ATR from TWAP 25,882 · at 19% of today's range
Levels:
  last week's high 26,142 (+296) - untouched
  yesterday's high 25,954 (+107) - break → retest
  30-min opening-range high 26,046 (+200) - untouched
  round 100 above the open 26,000 (+154) - untouched
  yesterday's close 25,922 (+75) - sweep
  round 100 below the open 25,900 (+54) - sweep
  30-min opening-range low 25,886 (+39) - sweep
  yesterday's low 25,550 (-297) - untouched
  last week's low 25,550 (-297) - untouched
Today's events (tested history, futures, after costs):
  11:15 ENGULF_LEVEL SELL - n 2,596, reached 1R 45%, net 2023-26 -0.77R (-18 pts) → no tested edge
  12:50 FVG_RETEST BUY - n 1,524, reached 1R 49%, net 2023-26 -0.53R (-9 pts) → no tested edge
  13:30 COMPRESSION_BREAK SELL - n 1,855, reached 1R 42%, net 2023-26 -0.34R (-10 pts) → no tested edge
  13:35 COMPRESSION_BREAK BUY - n 1,879, reached 1R 42%, net 2023-26 -0.34R (-12 pts) → no tested edge
  14:15 INSIDE15 SELL - n 1,650, reached 1R 37%, net 2023-26 -0.29R (-15 pts) → no tested edge
  14:25 FVG_RETEST SELL - n 1,699, reached 1R 50%, net 2023-26 -0.63R (-12 pts) → no tested edge
P(day high already in) 93% · P(day low already in) 37% (model, out-of-sample AUC .85 - context, not a signal)
**Tested rules** (afternoon trend = best available, NOT independently validated: in-sample threshold, futures walk-forward 2023-26 t 2.2 on 34 trades, option prices model-based - results/trend_audit.md):
  Afternoon trend: decided at 13:30 by the trend job (see its alert).
**Decision: NO TRADE now** - nothing else in the engine has a tested edge after costs (results/nifty_engine.md).
