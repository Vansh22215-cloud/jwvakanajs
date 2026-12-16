# H027 - EMA 60 / 260 alignment on 1-day, 4-hour and 1-hour (PRE-REGISTRATION)

Written 14 Dec 2026, BEFORE any result. Source: a strategy described to the owner by an acquaintance: "Put the 260 EMA
and the 60 EMA on the chart on three timeframes (1 day, 4 hour, 1 hour). When all three give a buy signal, buy on the
shorter timeframe; when it gives a sell, sell." The description has no stop, target or instrument. This file fixes one
reading of it, and every choice below is made before the data is read.

Prior evidence (stated up front): ATLAS's index research found that intraday trend-following pays only in narrow
conditions (H014: the 13:30 >= 1.2% move). A slow EMA-crossover system on an index usually earns roughly the market's drift
on the long side and loses on the short side after costs and whipsaws. Expectation: likely FAIL vs the control.
It is tested because the owner asked.

## Rule (fixed; no parameter search)
- **Data.** Real Kite index bars: the 1-minute history in data/{ix}_minute.parquet (NIFTY, BANKNIFTY, SENSEX) for
  1-hour and 4-hour bars. Daily bars come from the same minutes, plus data/{ix}_day.parquet before the minute history
  starts (only for the EMA warm-up).
- **Bars.** These match Kite's chart:
  - 1-hour bars start 09:15: 09:15, 10:15, ..., 14:15, plus the 15:15-15:30 bar.
  - 4-hour bars: 09:15-13:15 and 13:15-15:30.
  - Daily: one bar per session.
- **EMAs.** EMA(60) and EMA(260) of the CLOSE, standard EMA (alpha = 2 / (n + 1), not adjusted), on each timeframe
  separately. A timeframe is used only after 260 of its own bars exist.
- **Signal per timeframe (PRIMARY reading).** BUY when EMA60 > EMA260, SELL when EMA60 < EMA260.
- **Timing (no look-ahead).** At each 1-hour bar CLOSE, the system reads:
  - the 1-hour signal from that bar;
  - the 4-hour signal from the last COMPLETED 4-hour bar;
  - the daily signal from the PREVIOUS session (today's daily bar is not complete until 15:30).
- **Entry.** All three BUY -> long; all three SELL -> short. The fill is the OPEN of the next 1-hour bar. For the last bar
  of the day, that is the next session's 09:15 open, so the overnight gap is included.
- **Exit ("sell on the shorter timeframe").**
  - A long closes when the 1-HOUR signal turns SELL; a short closes when it turns BUY. The fill is the next 1-hour
    bar's open.
  - If all three signals are aligned the other way at that bar, the position reverses at the same price.
  - There is no stop and no target: the rule as described has none.
  - Positions are held overnight and across days.
- **Instrument.** The index FUTURE, 1 lot of today's size (NIFTY 65, BANKNIFTY 30, SENSEX 20). P&L uses the index points
  (spot) as the future's price change, so basis is not modelled.
- **Costs.**
  - Full Indian futures charges (algo/atlas/costs.py) and slippage of 0.01% per side.
  - ROLL: each calendar month-end crossed while holding adds one more round trip of charges and slippage.
  - Stress: slippage x5 (0.05% per side) and charges x1.5.
- **Capital note.** One futures lot needs about Rs 1.5-2.5 lakh margin, more than the project's paper fund. This test
  asks only whether the SIGNAL has an edge after costs. An option version for the owner's fund is follow-up work, and
  only after a PASS.

## Controls and reporting
- **Random-entry control (paired).** For every trade there is a random 1-hour bar from the same index and year (seed 27).
  It has the same side and the same holding length in 1-hour bars, and the same costs.
- **Benchmark (information only).** Buy-and-hold one lot over the same period.
- **Report.**
  - Rs per trade with a bootstrap 5-95% CI, win rate, max drawdown and the worst trade.
  - The halves (before / from 2023), stress, cost drag, holding time and trades per year.
  - Long vs short, the paired difference vs the control, and the total vs buy-and-hold.
- **Secondary, never selected.** STACKED reading: BUY = close > EMA60 > EMA260, SELL = close < EMA60 < EMA260. The
  exit is the 1-hour close crossing EMA60 against the position.
- **Verdict (PRIMARY, per index).** INCONCLUSIVE if n < 30. Otherwise PASS only if ALL of these hold:
  - the CI lower bound > 0;
  - both halves > 0;
  - stress > 0;
  - the paired difference vs the control has a CI lower bound > 0.
  Anything else is FAIL -> KILL. A PASS makes it a forward-paper candidate only, never a live rule.
