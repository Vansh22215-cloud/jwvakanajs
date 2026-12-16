📊 **NIFTY read 10:25** - 25,786.4 (-0.02% / -0.02 ATR from open)
State: **sideways** since 10:20 (before: no clear state)
Range used 0.59 of a normal day (ATR 311 pts) · +0.03 ATR from TWAP 25,776 · at 49% of today's range
Levels:
  last week's high 26,142 (+356) - untouched
  yesterday's high 26,050 (+264) - untouched
  30-min opening-range high 25,880 (+94) - untouched
  round 100 above the open 25,800 (+14) - break → fail
  yesterday's close 25,901 (+114) - untouched
  round 100 below the open 25,700 (-86) - sweep
  30-min opening-range low 25,737 (-50) - break → fail
  yesterday's low 25,815 (+29) - break → fail
  last week's low 25,550 (-236) - untouched
Today's events (tested history, futures, after costs):
  09:40 R100U_FAIL SELL - n 334, reached 1R 47%, net 2023-26 -0.56R (-17 pts) → no tested edge
  09:50 OR30L_BREAK SELL - n 1,109, reached 1R 43%, net 2023-26 -0.28R (-11 pts) → no tested edge
  09:50 R100D_SWEEP BUY - n 572, reached 1R 41%, net 2023-26 -0.90R (-19 pts) → no tested edge
  10:00 OR30L_FAIL BUY - n 540, reached 1R 43%, net 2023-26 -0.51R (-18 pts) → no tested edge
  10:00 ENGULF_LEVEL BUY - n 2,582, reached 1R 45%, net 2023-26 -0.67R (-16 pts) → no tested edge
  10:20 OR15L_RETEST SELL - n 349, reached 1R 65%, net 2023-26 +0.04R (-3 pts) → no tested edge
P(day high already in) 42% · P(day low already in) 40% (model, out-of-sample AUC .85 - context, not a signal)
**Tested rules** (afternoon trend = best available, NOT independently validated: in-sample threshold, futures walk-forward 2023-26 t 2.2 on 34 trades, option prices model-based - results/trend_audit.md):
  Afternoon trend: not active today (only on expiry day / the day before).
**Decision: NO TRADE now** - nothing else in the engine has a tested edge after costs (results/nifty_engine.md).
