# Killed studies (public)

Pre-registered strategy studies that FAILED their own pre-registered tests and were killed. Each report states its
verdict, sample size and costs; the `_prereg` files are the rules fixed before the data was read.

| Study | What it tested | Verdict |
|---|---|---|
| H024 | Filtered opening-range option buying + BTST momentum (BANKNIFTY) | KILL |
| H026 | Flipped 30-min level retest + 5-min candle trigger, ATM option buying | KILL |
| H027 | EMA 60/260 alignment on 1-day, 4-hour, 1-hour (index future) | KILL |
| H030-H032 | McMillan: put-call ratio contrarian, call ratio spread, covered call writing | KILL |
| H033 | Stock-option straddle replication | KILL |

All backtests use full Indian transaction costs plus spread/slippage; fewer than 30 trades is reported as
INCONCLUSIVE, never as a result. The study code depends on the private engine (option pricer, cost model) and is
not published.
