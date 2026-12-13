# H021-H025 - five option-strategy families from the owner's research list (PRE-REGISTRATION)

Written 13 Dec 2026, BEFORE any result. Owner order: "Backtest all this properly one by one."
Common rules: NIFTY primary (BANKNIFTY, SENSEX secondary where data exists), 2019-01 .. 2026-12, full Indian charges
per leg (config/atlas/charges.yaml), slippage on every fill, Rs per lot of the era + return on max loss, bootstrap
5..95% CI, halves 2019-2022 / 2023-2026, stress run, <30 trades = INCONCLUSIVE. ONE primary variant per family;
everything else is sensitivity (reported as "share of variants positive", never cherry-picked).

Regime inputs (known at entry, never later): India VIX close; IVR = (VIX - 252d min) / (252d max - 252d min);
IVP = share of the last 252 days with VIX below today; VRP proxy = VIX - 20d realised NIFTY vol (close-to-close,
annualised). Event days (the only calendar we hold): Union Budgets 2019-02-01, 2019-07-05, 2020-02-01, 2021-02-01,
2022-02-01, 2023-02-01, 2024-02-01, 2024-07-23, 2025-02-01, 2026-02-01; election results 2019-05-23, 2024-06-04.
RBI policy dates are NOT available (stated limitation).

## H021 - regime-filtered defined-risk short premium (iron condor / credit spreads), positional, REAL EOD prices
Data: exchange bhavcopy closes (Release assets eod_YYYY-MM). Entry at the entry day's close, marked at every close.
- Programs: WEEKLY = each expiry, entered on the trading day with days-to-expiry closest to 7 (5..9);
  MONTHLY = each monthly expiry, entered on the trading day closest to 35 DTE (25..45). One position per expiry.
- Short strikes: OTM call / put whose delta (Black-Scholes from that close's IV) is closest to 0.20 (grid 0.15 / 0.20
  / 0.25). Long wings W points beyond (NIFTY 100 / 200 / 300; BANKNIFTY x2; SENSEX x3). Structures: IC (both
  sides), PCS (put credit spread only), CCS (call credit spread only). All legs must have traded that day.
- Exits (checked at each close): take profit when profit >= 50% of the credit; stop when loss >= 2x credit (alt 1.5x);
  else close at the close of the last trading day BEFORE expiry (alt: hold to expiry, settle at intrinsic).
- Fills: close price -/+ max(Rs 0.5, 1% of price) per fill (stress: x2 and charges x1.5).
- Filters: F0 none; F1 IVR >= 50 (primary); F2 F1 + range regime (|NIFTY 20-day return| < 3%); F3 F2 + no event day
  between entry and expiry; F1b IVP >= 50 (robustness).
- PRIMARY: NIFTY IC, delta 0.20, W 200, TP 50%, stop 2x, exit day before expiry, F1 - reported for WEEKLY and MONTHLY.
- Claim holds if: primary mean > 0 with CI > 0, both halves > 0, stress > 0, AND F1 - F0 (per-trade) >= 0.
  Real exchange prices, but daily closes only (intraday stops unseen, close prints are not executable quotes):
  a pass makes it a forward-paper candidate, not a live strategy.

## H022 - expiry-day (0DTE) theta capture, intraday, SEMI-SYNTHETIC prices (gate unmet -> at most PARK)
Days: every NIFTY expiry day 2019+ (SENSEX expiry days 2024+ secondary). Prices: Black-Scholes on the real 1-min
index with the PREVIOUS day's bhavcopy IV per strike (IV constant in the day - stated limitation: no intraday IV
crush or spike). Fills: 0.5% spread each side + full charges.
- Structures: SS short straddle ATM; SG short strangle +-100; IF iron fly ATM, wings +-200; IC short +-100, long +-300.
- Entry 09:20 (alt 10:00). Exit 15:15 (alt 15:00).
- Stops: naked SS/SG per-leg stop when a leg's price >= entry x 1.3 (alt 1.5), checked at the adverse 1-min extreme;
  defined IF/IC basket stop when structure loss >= 0.5 x credit (alt 1.0 x).
- Filters: F0 none; F1 skip if VIX at 09:15 is in the top third of its last 252 days; F2 F1 + |opening gap| < 0.5%.
- PRIMARY: IF (defined risk, as the owner prefers), 09:20, basket stop 0.5 x credit, 15:15, F1. Secondary primary:
  SS with 30% per-leg stops, F1.
- Spot check on REAL captured 1-min option prices for every expiry day we hold (Dec 2026): same rules, descriptive.
- Claim holds if primary CI > 0, both halves > 0, stress > 0 (then PARK until real-quote validation).

## H023 - IV rank / VRP as a selector (filter, not standalone)
Uses the trades of H021, H022, H024 and the H020 coin-flip control (sell vs buy on the same days).
- Claim: selling does better in high IVR, buying in low IVR. Test: per IVR tercile (and VRP tercile), mean P&L of
  the H021/H022 primaries (any filter off) and of H024-ORB; and the H020 control difference (sell 1-ITM - buy 1-ITM).
- Selector is useful if the top-tercile minus bottom-tercile difference has a CI excluding 0 in the predicted
  direction (sell: top > bottom; buy: bottom > top) AND the effect has the same sign in both halves.

## H024 - momentum / breakout option buying
(a) ORB, intraday, semi-synthetic: opening range 15 / 30 / 60 min; first 5-min close beyond the range before 14:00
-> buy the ATM option of the nearest expiry at the next minute; exit at premium -30% (alt -40%), +60% (alt none),
or 15:15; one trade a day. Filters: F1 narrow range (width < its 20-day median), F2 VWAP side, F3 trend (close vs
20-day average), F4 = all three. PRIMARY: ORB-30, F4, -30% / +60%. Compare against F0 and the same days with the
direction flipped (control).
(b) BTST, REAL EOD prices: each day, for the nearest NIFTY expiry with >= 2 trading days left, the CE and the PE whose
PREVIOUS close was nearest Rs 100 (alt 50 / 150); if today's close >= 1.5 x the previous close, buy at today's close
(+slippage), sell at the next day's OPEN (alt next close) (-slippage); full charges. PRIMARY: Rs 100, 1.5x, next open.
- Claim holds if the primary CI > 0, both halves > 0, stress > 0 (ORB also beats its flipped control).

## H025 - vertical debit spreads vs naked buying for directional views
Signals: H014 live NIFTY trend days, all-days trend, coin-flip control (H020 framework, same entry / index stop /
15:15 / Rs 1,264 cap) and the H024 ORB-30 signals.
Structures: B1 naked buy 1-ITM (live); D1 debit spread buy 1-ITM, sell 2 strikes further OTM; D2 buy ATM, sell 4
strikes OTM; SP credit spread (from H020) for reference.
- Claim: debit spreads are better risk-adjusted. Test: paired mean difference vs B1, and the difference in
  mean / standard deviation per trade (bootstrap CI). "Better" = risk-adjusted CI > 0 without a mean CI < 0.

Nothing here changes a live rule; any adoption needs the owner's approval.

## Addendum 13 Dec 2026 (written after the first H022 run, BEFORE the corrected run) - H022-R
Two defects found in the first H022 run, fixed before any re-run:
1. The VIX filter read the wrong folder (data/atlas instead of data/), so F1 never removed a day (F1 == F0). Fixed.
2. Pricer clock: IV is implied from the previous day's close on a CALENDAR clock (1,440 min to a next-day expiry), then
   held for the expiry day, when only ~375 min are left. The overnight then "uses up" ~75% of the priced variance, so
   expiry-day premiums are understated (~half), which biases short premium DOWN and long premium UP.
   Measured directly: model price at 09:15 (previous-day IV, index open) vs the REAL bhavcopy OPEN of the same
   expiry-day contract (ATM, +-1, +-2, +-3 strike steps), median ratio per moneyness, all expiry days.
H022-R (now the PRIMARY pricing for H022): IV implied per strike from that contract's REAL expiry-day OPEN print and
the index open at 09:15 (known before the 09:20 entry; no lookahead for liquid strikes - illiquid strikes whose first
trade is later are a stated limitation), then the same rules, primaries, filters and decision rule as above.
The registered previous-day-IV run is still reported beside it. The same clock issue affects expiry-day trades in
H014 / H020 / H024 (buyers favoured); H024 reports its expiry-day trades separately, and the bias table quantifies it.
