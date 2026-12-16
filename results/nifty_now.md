📊 **NIFTY read 14:25** - 25,655.5 (-0.53% / -0.44 ATR from open)
State: **strong bearish trend** since 14:15 (before: no clear state)
Range used 0.74 of a normal day (ATR 311 pts) · -0.28 ATR from TWAP 25,743 · at 3% of today's range
Levels:
  last week's high 26,142 (+486) - untouched
  yesterday's high 26,050 (+395) - untouched
  30-min opening-range high 25,880 (+225) - untouched
  round 100 above the open 25,800 (+144) - break → fail
  yesterday's close 25,901 (+245) - untouched
  round 100 below the open 25,700 (+44) - sweep
  30-min opening-range low 25,737 (+81) - break → fail
  yesterday's low 25,815 (+160) - break → fail
  last week's low 25,550 (-106) - untouched
Today's events (tested history, futures, after costs):
  10:50 ENGULF_LEVEL SELL - n 2,596, reached 1R 45%, net 2023-26 -0.77R (-18 pts) → no tested edge
  11:40 COMPRESSION_BREAK SELL - n 1,855, reached 1R 42%, net 2023-26 -0.34R (-10 pts) → no tested edge
  12:25 DLX_SWEEP BUY - n 548, reached 1R 39%, net 2023-26 -1.06R (-20 pts) → no tested edge
  13:05 COMPRESSION_BREAK BUY - n 1,879, reached 1R 42%, net 2023-26 -0.34R (-12 pts) → no tested edge
  14:15 DLX_SWEEP BUY - n 548, reached 1R 39%, net 2023-26 -1.06R (-20 pts) → no tested edge
  14:30 BOS15 SELL - n 237, reached 1R 19%, net 2023-26 -0.04R (-0 pts) → no tested edge
P(day high already in) 96% · P(day low already in) 19% (model, out-of-sample AUC .85 - context, not a signal)
**Tested rules** (afternoon trend = best available, NOT independently validated: in-sample threshold, futures walk-forward 2023-26 t 2.2 on 34 trades, option prices model-based - results/trend_audit.md):
  Afternoon trend: not active today (only on expiry day / the day before).
**Decision: NO TRADE now** - nothing else in the engine has a tested edge after costs (results/nifty_engine.md).
