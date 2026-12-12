# H020 - Express the signal by BUYING the option or by SELLING the opposite option? (PRE-REGISTRATION)

Written 12 Dec 2026, BEFORE any result. Owner idea 12 Dec: "rather than buy call and buy put, we sell CE and buy CE
only" - i.e. a bearish view is expressed by SELLING a call instead of BUYING a put (and the mirror: a bullish view by
selling a put). Question: which is better, and WHEN.

## Structures (1 lot NIFTY, nearest expiry, same entry 13:30 / index stop / 15:15 exit / Rs 1,264 net loss cap)
Bearish signal: (B1) BUY 1-ITM PE (live)  (S1) SELL 1-ITM CE (owner's idea, same delta size)  (S0) SELL ATM CE
(SP) bear call spread: sell ATM CE + buy CE 4 strikes higher (the version a Rs 25k fund can margin).
Bullish signal: mirror - BUY 1-ITM CE (live) / SELL 1-ITM PE / SELL ATM PE / bull put spread.
"Owner's book" = buy CE on bullish + sell CE on bearish, vs the live book (buy CE / buy PE).

## Signal sets
1. LIVE: H014 afternoon-trend signals on expiry / pre-expiry days (2019+, the live rule).            [primary]
2. ALL-DAYS: the same 13:30 trend rule on every day (larger sample, nearest expiry).                 [secondary]
3. CONTROL: a seeded coin-flip direction at 13:30 every day (no skill) - isolates the pure structure effect
   (time decay vs paying premium) from the signal.

## Pricing and costs
Semi-synthetic (bhavcopy IV + Black-Scholes on the real NIFTY minute path; expiry day uses the previous day's IV).
Bought legs fill at price x (1 + 0.5%), sold legs at price x (1 - 0.5%), and the reverse on exit; full option charges
(STT on the sell side, exchange, GST, stamp, brokerage) per leg. Loss cap: structure net P&L at the bar's adverse
index extreme <= -Rs 1,264 -> exit at -1,264, or at the bar-open value if already worse (gap fill).
LIMITATION (pre-stated): IV is constant within the day, so vega P&L (IV jumping on sell-offs, IV crush) is NOT in the
numbers. This favours the short side on fast moves; verdicts are capped at PARK until real captured quotes check it.

## Metrics
Rs/trade with 5..95% CI, total, win %, max drawdown, worst trade, average premium paid / credit received, margin
(ESTIMATE: naked short ~ Rs 1-1.5 lakh/lot; spread ~ its max loss), paired difference vs the live buy leg with CI,
both halves (2019-22 / 2023-26), stress (spread 1%, charges x1.5).
WHEN: the same paired difference split by days to expiry (0 / 1 / 2+), India VIX at entry (terciles), and the
realised index move 13:30->exit in the signal's direction (against / small / big) - the last one is descriptive
(known only afterwards) and explains the mechanism, it is not a rule.

## Decision rule (fixed now)
A sell structure "beats" the buy leg if the paired difference CI is above 0 in the primary set, positive in both
halves and under stress. A structure that needs margin above the Rs 25,271 fund (naked shorts) can only be "better
in principle"; the practical answer comes from the spread. Semi-synthetic -> at most PARK; no live change without
the owner's approval.
