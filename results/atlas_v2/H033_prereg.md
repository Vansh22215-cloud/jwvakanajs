# H033 - H029's straddle-on-cheap-IV rule, replicated on F&O STOCK options (PRE-REGISTRATION)

Written 15 Dec 2026, after H029 (index: +Rs 7,462/trade, n 19, INCONCLUSIVE) and BEFORE any stock-option result.
- **Purpose.** An out-of-sample test of the same McMillan principle with many more independent trades: buy straddles
  only when implied volatility is cheap in its own history AND below realised volatility.
- **Freedom.** Nothing in H029 is tuned. The only changes are the ones a stock forces, listed here.
- **Engine.** algo/atlas/research/h033.py. **Report.** results/atlas_v2/H033.md.

## Data (REAL exchange EOD, NSE F&O bhavcopy, 2019-01 to the last file)
- **Stock price.** The near-month stock FUTURE close, discounted: S = F x exp(-r T). The old bhavcopy format carries
  no underlying price.
- **Options.** Monthly stock options (OPTSTK). Mark = the close if traded that day, else the exchange settle.
- **Universe.** Every stock with options on that day, taken from the bhavcopy itself, so no survivorship bias.

## Signal (decision at day d's close; one position per stock at a time)
- **Expiry and strike.**
  - The monthly expiry with 30-50 days to run.
  - The ATM strike = the strike nearest S where both CE and PE TRADED on d.
- **ATM IV.** The mean of the IVs implied from the real CE and PE closes.
- **IV percentile.** The stock's ATM IV vs its own trailing 252 sessions of the same measure (at least 120 values;
  India VIX does not describe a single stock).
- **HV20.** The 20-session close-to-close realised volatility of S, annualised.
- **PRIMARY rule.** IV percentile <= 20 AND ATM IV < HV20 (H029's numbers).
- **Corporate-action guard.** No signal if any daily |return| of S in the last 20 sessions is > 25%. A split or
  bonus fakes HV20 and breaks the strike series.
- **Liquidity guard.** Both legs must have traded on d AND on the fill day.

## Trade
- **Fill.** The next session's close. 1 lot of the era: 1 CE + 1 PE.
- **Exit (H029's rules).** The mark >= 1.5 x the debit (target), else the first close with <= 10 days to expiry (time).
  It fills at the next session's close.
- **Dropped trades.** A trade is DROPPED and counted if either leg has no mark for 2 consecutive sessions during the
  hold, or S moves more than 25% in one session (a corporate action, not a market move).
- **Costs.**
  - Stock options are wider than index options, so slippage is max(Rs 0.05, 2% of the price) per leg per side,
    plus full option charges on rupee values.
  - STRESS: slippage x2 (4%), charges x1.5.

## Metrics and verdict
- **The usual table.** Net, n, win %, PF, max DD, Sharpe, halves (before / from 2023), stress.
- **Clustering.** Signals cluster in calm months across many stocks at once, so trades are NOT independent.
  The verdict CI is a CLUSTER bootstrap that resamples entry MONTHS (5-95%).
- **Control.** The same straddle on EVERY stock with a valid 30-50 DTE ATM IV on the first session of each month
  (unfiltered), with the same exits and costs.
- **PASS needs all of:**
  - the cluster-bootstrap CI lower bound > 0;
  - both halves > 0;
  - stress mean > 0;
  - the primary mean > the control mean;
  - at least 30 distinct entry months.

  Fewer than 30 trades = INCONCLUSIVE. Anything else is FAIL -> KILL.
- **If PASS.** It supports H029 as a forward-paper candidate (index and / or stocks). It is still not a live rule
  without the owner's approval.
