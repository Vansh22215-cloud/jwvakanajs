# H029-H032 - four strategies from McMillan, "Options as a Strategic Investment" (PRE-REGISTRATION)

Written 15 Dec 2026, BEFORE any result. The owner pointed to the book (the study guide to the 4th edition) and asked
for its strategies to be backtested one by one. The book gives principles, not exact parameters, so every number
below is fixed here, once, and never tuned. Engine: algo/atlas/research/mcmillan.py. Reports: H029.md ... H032.md.

## Common to all four
- **Data.**
  - Options: REAL exchange EOD prices from the NSE / BSE F&O bhavcopy, the same source as H021 (marks: close if the
    contract traded that day, else the exchange settle price).
  - Index futures: the real near-month FUTIDX close from the same files.
  - Index: the daily close.
  - No modelled option prices anywhere in H029-H032.
- **Timing (no look-ahead).** Every decision uses data up to the close of day d. The fill is at the close of the NEXT
  session (d+1). This applies to entries and exits alike.
- **Costs.**
  - Options: slippage of max(Rs 0.5, 1% of the price) per leg per side (the H021 real-EOD model), plus full charges
    (algo/atlas/costs.py: brokerage, STT, exchange, SEBI, stamp, GST).
  - Futures: 0.01% per side plus futures charges.
  - STRESS column: slippage x2, charges x1.5.
  - The expiry settlement of an option is at intrinsic value, with no slippage (STT on exercise is ignored).
- **Size.** 1 lot of the era, from the bhavcopy (old-format rows: value / (contracts x price)).
- **Halves.** Before 2023 / from 2023. **Sample rule.** n < 30 = INCONCLUSIVE.
- **Periods.** NIFTY and BANKNIFTY 2019-01 to the last file. SENSEX from 2024-01 where it applies.
- **Metrics.** Net PnL, n, win rate, profit factor, max drawdown, Sharpe (P&L per exit day over every session, zeros
  included, x sqrt(252)), Rs/trade with a bootstrap 5-95% CI, halves and stress.
- **Verdict.** PASS needs:
  - the pooled CI lower bound > 0;
  - both halves > 0;
  - stress mean > 0;
  - every index with n >= 30 > 0;
  - plus the study-specific condition below.

  Anything else is FAIL -> KILL. A PASS only makes the strategy a forward-paper candidate.

## H029 - volatility buying: long ATM straddle when implied volatility is cheap
McMillan's main volatility trade: buy straddles when implied volatility is low in its own range AND below realised
volatility, hold for weeks, and let time stops (not price stops) control the risk.
- **Expiry.** The monthly expiry (the last expiry of its calendar month) with 30-50 days to expiry at the decision.
- **Strike.** The ATM strike = the strike nearest the index close where both CE and PE traded.
- **PRIMARY signal (checked every session; one position per index at a time):**
  - India VIX percentile <= 20 (its own trailing 252 sessions, as of d's close), AND
  - ATM implied volatility < HV20.
    - ATM IV = the mean of the IVs implied from the real CE and PE closes.
    - HV20 = the 20-session close-to-close realised volatility of the index, annualised.
- **Exit:**
  - target: the straddle's mark >= 1.5 x the entry debit;
  - else time stop: the first close with <= 10 days to expiry.
  - No price stop.
- **SECONDARY "unconditional".** The same straddle bought every month without the filter (decision on the session
  with days-to-expiry closest to 45). Same exits.
- **Extra condition for a PASS.** The primary's mean must beat the unconditional mean: the filter has to add value.

## H030 - put-call ratio contrarian (McMillan's sentiment indicator)
- **Ratio.** EQUITY-only put-call ratio per session = sum of stock-option (OPTSTK) put contracts / call contracts,
  NSE.
  - MA21 = its 21-session moving average.
  - Its percentile p = within the trailing 252 sessions, inclusive.
- **BUY.** p >= 90 on any of the last 10 sessions (extreme pessimism), AND MA21 today < MA21 3 sessions ago (the
  ratio has rolled over).
- **SELL.** p <= 10 on any of the last 10 sessions, AND MA21 today > MA21 3 sessions ago.
- **Trade.**
  - 1 lot of the near-month index future (NIFTY, BANKNIFTY), long on BUY / short on SELL.
  - Held 20 sessions. Signals during a hold are ignored.
  - A future that expires during the hold is rolled at the close of the session before its expiry, which costs a
    round trip.
  - SENSEX is excluded: BSE SENSEX futures barely trade.
- **SECONDARY.** The same rules on the INDEX-option put-call ratio of each index's own options.
- **Control.** Random entries with the same side, hold and year (seeded, 1 control per trade).
- **Extra condition for a PASS.** The paired (trade - control) CI lower bound > 0.

## H031 - call ratio spread (McMillan's neutral-to-mildly-bullish ratio spread)
- **Entry.** Each monthly expiry. The decision is on the session with days-to-expiry closest to 35 (25-45).
- **Legs.** BUY 1 CE nearest 0.50 delta, SELL 2 CE nearest 0.25 delta (real-close IV, traded strikes only).
- **Exit (McMillan's "action point").**
  - Stop: the index closes at or above the upside expiry break-even, B = Ks + (Ks - Kl) + net credit (a debit
    counts negative).
  - Target: the mark-to-market profit >= 50% of the maximum profit, (Ks - Kl) + net credit.
  - Otherwise: exit on the last session before expiry.
- **SECONDARY.** The put ratio spread (BUY 1 PE 0.50 delta, SELL 2 PE 0.25 delta, the mirror stop).
- **Note.** The naked short option needs about Rs 1-2 lakh of margin per lot. Rs/trade is reported, along with
  return on an assumed Rs 1.5 lakh of margin.

## H032 - covered call writing on the index (buy-write)
- **Entry.** Each monthly expiry. The decision is on the session with days-to-expiry closest to 30 (25-45).
- **Position.**
  - LONG 1 lot of the index future of that SAME expiry (SENSEX: the index close stands in for the future).
  - SHORT 1 lot of the CE nearest 0.25 delta, same expiry.
  - Held to expiry: the future settles at the final index close, the call at intrinsic value.
- **The question.** Does writing the call ADD money over simply holding the long future?
  - The paired difference per cycle is exactly the short call's net P&L.
  - The verdict is on that call leg: pooled CI lower bound > 0, both halves > 0, every index with n >= 30 > 0.
- **Also reported.** The covered vs plain-long total, Sharpe and max drawdown, per index.

## After these four
Other strategies from the book that fit the data, such as protective puts, calendar spreads or butterflies, are
pre-registered separately before they run.
