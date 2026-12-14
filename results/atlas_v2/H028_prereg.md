# H028 - the owner's option-buying strategy config, 10 strategies (PRE-REGISTRATION)

Written 15 Dec 2026, BEFORE any result. Input: config/atlas/option_buying_strategies.json (schema 1.0, supplied by the
owner, copied unchanged). Engine: algo/atlas/research/h028.py. It parses each strategy's legs, entry_rules and
exit_rules and applies global_filters. Every term the file leaves undefined is fixed below, before the data is read.
Prior evidence: H024 (ORB option buying) and H026 were KILLED, and H025 found naked buying the least bad structure.
Expectation: most strategies FAIL. Nothing here can become a live rule. A PASS only makes a strategy a forward-paper
candidate.

## Data, pricing, sample
- **Index and options.** Real Kite 1-minute index bars. Option prices are SEMI-SYNTHETIC: Black-Scholes on the real
  minute index, with IV per strike from the exchange bhavcopy, the same pricer as H024-H027.
  - IV known at entry (audit B04/B11): expiry days use that day's open print; other days use the previous close.
  - A multi-day hold re-prices each day with that day's anchor.
- **Periods.** NIFTY and BANKNIFTY 2019-01 to the last bar; SENSEX 2024-01 to the last bar (the bhavcopy archive limits).
- **Lot.** The lot of the era, from the bhavcopy, times qty_multiplier per leg.
- **IV percentile.** India VIX percentile in its own trailing 252-day window (algo/atlas/research/regime.py), from
  the PREVIOUS session's close. It is used for both `india_vix_percentile` and `iv_percentile`; BANKNIFTY and SENSEX
  use it as a proxy.
- **Sample rule.** Fewer than 30 trades = INCONCLUSIVE.

## Things the data cannot supply (reported, never faked)
- **Volume.** Index minute bars carry no volume (always 0). Any clause using `volume` cannot be evaluated.
  - The AS-SPECIFIED strategy is reported UNTESTABLE (missing: volume).
  - A DEVIATION run with every volume comparison removed is reported beside it and labelled as such.
- **VWAP.** It needs volume. The equal-weight mean of the typical price (H+L+C)/3 since 09:15 is used instead, the same
  proxy the live trend rule uses.
- **Catalysts.** The only event list is regime.EVENTS (12 Budget / election-result days, 2019-26).
  - `catalyst_within_24h` = an EVENTS day is the next session.
- **Undefined terms.** STRAT_06 `expected_gap_move_pct` and STRAT_07 `directional_catalyst_bias` have no data source:
  UNTESTABLE. No deviation run: removing them would leave a different strategy.

## Global filters
- **Slippage (config).** 5 bps (0.05%) of the option price per leg per side, plus brokerage Rs 20 per order and every
  statutory charge (STT, exchange, SEBI, stamp, GST: algo/atlas/costs.py).
  - REALISTIC column: 0.5% of the price per side instead of 5 bps. The measured near-ATM spread is 0.3-1.1% of mid
    (results/options_data). 5 bps understates it.
  - Both are reported. The verdict uses the REALISTIC column.
- **Delta targeting.** Pick the strike whose Black-Scholes delta (that strike's IV, at entry) is nearest the target, over
  ATM +- 15 strikes. CE delta > 0; PE uses |delta|.
- **Naked-buying IV filter.** A strategy whose legs are a single BUY (01-04) trades naked only if the IV percentile
  is <= 75. Otherwise it trades `fallback_high_iv_mode` = debit_spread: BUY the target-delta leg and SELL the same type at
  half that delta.
- **default_directional_delta_range [0.5, 0.7].** Information only: every strategy names its own target_delta.

## Strategies (AS SPECIFIED unless noted; all entries at the next 1-minute open after the signal bar CLOSES)
- **Common to all intraday strategies (01-04).**
  - One trade per strategy per index per day: the first signal.
  - Expiry: the nearest weekly.
  - Index stop and target are checked on 1-minute bars; a stop and a target in the same minute count as the stop.
  - A gap through a level fills at that minute's open.
- **01 ORB.** ORB = 09:15-09:30 high/low (15 min).
  - Signal: a 5m bar closing 09:30-11:30 with close > orb_high (long) / < orb_low (short), the volume clause, and VIX
    percentile <= 75.
  - Stop: the NEARER of orb_low and VWAP that lies below the entry (short: mirror).
  - Target: 2R. Trail: exit when a 5m close < EMA20 (CE) / > EMA20 (PE). Square-off 15:15.
- **02 VWAP + EMA pullback.**
  - Signal: as written, on 5m bars closing 09:45-14:30.
  - Stop: the lowest low (short: highest high) of the signal bar and the 2 bars before it.
  - Target: 2.5R. Square-off 15:15.
- **03 Liquidity sweep.**
  - key_support / key_resistance = the PREVIOUS session's low / high.
  - Sweep bar (5m): low < support and close > support (short: mirror).
  - bull_choch_confirmed: within the next 6 5m bars (30 min), a 5m CLOSE above the most recent swing high confirmed
    before the sweep. A swing is a pivot with 2 bars on each side, from today's bars. Entry is at that close.
  - Stop: the sweep bar's low (short: high).
  - Target: the NEARER of the previous session's high (short: low) and 2.5R.
  - Entry window 09:30-14:45; square-off 15:15.
- **04 Gamma blast.**
  - Expiry days only: the index's own weekly expiry is today.
  - range_*_2_5h = the high / low of 5m bars 11:00-13:30 (the 2.5 hours before the window).
  - Signal: a 5m close beyond the range, 13:30-14:50, plus the volume clause.
  - Target delta 0.35. Stop: option price <= 50% of entry (minute adverse extreme).
  - Take profit: when the price reaches 3x entry (+200%), HALF the quantity exits there. The rest exits at the
    15:20 square-off, or at the entry price if it falls back there first.
- **05 Long straddle.**
  - Condition: IV percentile < 30 and catalyst_within_24h.
  - Entry: 15:00 the session before the event. Delta 0.5 CE and PE; the nearest expiry after the event day.
  - Exit, checked on 15m bars from the event day's open: combined value <= 70% of the debit (stop), or >= 150%
    (target). Otherwise exit at the first 15m close of the event day (09:30): "immediate post-event", the
    15-minute max hold.
- **06 Long strangle.** UNTESTABLE (expected_gap_move_pct undefined).
- **07 Strap / strip.** UNTESTABLE (directional_catalyst_bias undefined).
- **Common to the 1-hour strategies (08-10).**
  - Checked at 1h bar closes (Kite-style 1h bars from 09:15). At most one position per strategy per index, and at
    most one ENTRY per day.
  - Expiry: the nearest with >= 7 calendar days to run.
  - Values are marked on 1h closes and re-priced daily.
  - min_dte_exit d: exit at the first 1h close when (expiry - today) <= d calendar days.
- **08 Bull call spread.**
  - Condition: daily_trend == BULLISH, 1h close > EMA20 (1h), and IV percentile > 40.
  - daily_trend BULLISH = the previous daily close > EMA50 (daily) and EMA20 > EMA50 (daily); BEARISH is the
    mirror.
  - Legs: BUY delta 0.6 CE, SELL delta 0.3 CE.
  - Stop: spread value <= 50% of the net debit, OR a 1h close < swing_low (the lowest daily low of the 5 sessions
    before entry).
  - Target: spread value >= 70% of the strike width. min_dte_exit 1.
- **09 Bear put spread.** The mirror of 08.
- **10 Ratio backspread.**
  - multi_day_consolidation_breakout = the previous 10 sessions' high-low range <= 4% of the index, and a 1h close
    above it (CALL variant) or below it (PUT variant).
  - Legs: SELL delta 0.55, BUY 2x delta 0.30, same type.
  - net_entry_cost <= small_debit_or_credit: the net debit per unit is <= 0.15% of the index (a credit always
    passes).
  - Stop: a 1h close back inside the 10-day range. Take profit trail_on_runaway_trend = exit at a 1h close back
    across EMA20 (1h) against the position. min_dte_exit 2.

## Report and verdict
- **Report.** Per strategy, index and pooled:
  - Net PnL, number of trades, win rate, profit factor, max drawdown, and Sharpe. Sharpe = daily P&L over every
    session in the span (zeros included), mean / sd x sqrt(252).
  - Net per trade with a bootstrap 5-95% CI, the halves (before / from 2023), and both cost columns.
- **Verdict per strategy (REALISTIC costs, pooled over indices).** INCONCLUSIVE if n < 30. Otherwise PASS only if:
  - the CI lower bound > 0;
  - both halves > 0;
  - every index with n >= 30 has a mean > 0.
  Anything else is FAIL -> KILL.
- **No parameter is tuned.** The config's numbers are used as given.
