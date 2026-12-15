📊 **NIFTY read 11:25** - 25,871.3 (-0.56% / -0.43 ATR from open)
State: **sideways** since 11:25 (before: volatility contraction)
Range used 0.70 of a normal day (ATR 338 pts) · -0.03 ATR from TWAP 25,882 · at 24% of today's range
Levels:
  last week's high 26,142 (+271) - untouched
  yesterday's high 26,046 (+175) - sweep
  30-min opening-range high 26,050 (+179) - untouched
  round 100 above the open 26,100 (+229) - untouched
  yesterday's close 25,932 (+60) - sweep
  round 100 below the open 26,000 (+129) - break
  30-min opening-range low 25,892 (+21) - break → retest
  yesterday's low 25,798 (-73) - untouched
  last week's low 25,550 (-321) - untouched
Today's events (tested history, futures, after costs):
  09:35 PDC_SWEEP BUY - n 419, reached 1R 42%, net 2023-26 -0.47R (-10 pts) → no tested edge
  09:35 OR15L_BREAK SELL - n 1,242, reached 1R 45%, net 2023-26 -0.29R (-13 pts) → no tested edge
  09:50 OR30L_BREAK SELL - n 1,109, reached 1R 43%, net 2023-26 -0.28R (-11 pts) → no tested edge
  09:55 OR30L_RETEST SELL - n 301, reached 1R 62%, net 2023-26 -0.17R (-2 pts) → no tested edge
  10:05 FVG_RETEST SELL - n 1,699, reached 1R 50%, net 2023-26 -0.63R (-12 pts) → no tested edge
  10:10 ENGULF_LEVEL SELL - n 2,596, reached 1R 45%, net 2023-26 -0.77R (-18 pts) → no tested edge
P(day high already in) 83% · P(day low already in) 24% (model, out-of-sample AUC .85 - context, not a signal)
**Tested rules** (afternoon trend = best available, NOT independently validated: in-sample threshold, futures walk-forward 2023-26 t 2.2 on 34 trades, option prices model-based - results/trend_audit.md):
  Afternoon trend: ACTIVE DAY. Now -0.56%, needs ±1.2% and the right side of TWAP at 13:30 → watch
**Decision: NO TRADE now** - nothing else in the engine has a tested edge after costs (results/nifty_engine.md).
