# H028b - STRAT_06 (long strangle) and STRAT_07 (strap / strip) with the missing inputs defined (PRE-REGISTRATION)

Written 15 Dec 2026, BEFORE any STRAT_06 / 07 result. H028 found both UNTESTABLE: `expected_gap_move_pct`,
`breakeven_move_pct` and `directional_catalyst_bias` had no definition. The owner then supplied candidate formulas
and model fields: `gap_model` and `bias_model`, now added to config/atlas/option_buying_strategies.json. Where the
proposal offered alternatives, one PRIMARY reading is fixed here, and the verdict uses only that reading. The others
are SECONDARY: reported, never the verdict.

Everything else follows results/atlas_v2/H028_prereg.md: pricer, IV known at entry, lot of the era, both cost
columns, metrics, sample rule and verdict rule. No parameter is tuned.

## Timing (both strategies)
- **Entry.** Neither config condition has a catalyst clause, so every session is a candidate.
  - Entry is at 15:00. Expiry: the nearest one AFTER the next session.
  - IV percentile: the previous session's VIX percentile, as in H028.
- **Exit.** Checked at 15-minute closes from the next session's open.
  - Stop: the combined value at or below (1 - stop%) of the debit.
  - Target: the combined value at or above (1 + target%) of the debit.
- **Deadline.**
  - STRAT_06 has `max_hold_post_event_minutes` = 15, so it exits at the next session's 09:30 close, the same as
    STRAT_05.
  - STRAT_07 gives no max hold, so it exits at the next session's last 15-minute close.
- **Next-session pricing.** The next session's own IV anchor: its previous close, or its open print on an expiry day.
  The post-event IV crush is not modelled, the same limit as H028.

## STRAT_06 - expected_gap_move_pct vs breakeven_move_pct
- **breakeven_move_pct** = 100 x ((Kc + D) - (Kp - D)) / (2 S).
  - This is the mean distance from spot to the two expiry breakevens.
  - Kc / Kp are the 0.25-delta call / put strikes, D the combined debit per unit, S the index at entry.
  - The proposal's formula `(Kc + Cc - Kp + Pp) / S` is the breakeven WIDTH without the second premium. The mean
    distance is used instead, because it is the move the strangle actually needs.
- **Rule.** expected_gap_move_pct > breakeven_move_pct x (1 + min_edge_buffer_pct / 100), with buffer 0.25 as given.
- **PRIMARY expected_gap_move_pct** = gap_model.method "historical_event_75th_pct_or_atr":
  - If the next session is a regime.EVENTS day and at least 5 earlier events of the SAME type are in the data: the 75th
    percentile of their absolute open gaps, |open(E) / close(E-1) - 1|.
    - Types: Budget, or election result (2019-05-23, 2024-06-04).
  - Otherwise: atr_multiplier x ATR14 / close, from the daily bars up to the PREVIOUS session.
    - ATR14 = the simple mean of the true range.
    - atr_multiplier = 1.0, or 1.5 when the next session is an event (the proposal's range for catalyst windows).
- **SECONDARY "implied move"**: 0.85 x (ATM CE + ATM PE) / S at entry, the same expiry.
  - Under one IV per strike this is nearly the strangle's own price restated, so it tests little. It is shown for
    completeness only.

## STRAT_07 - directional_catalyst_bias
- **Inputs.**
  - Trend: the return from the close 5 sessions before the entry day to the index at entry.
    - >= +1.0% (min_return_pct_threshold) gives BULLISH, <= -1.0% BEARISH, else NEUTRAL.
  - Skew: IV of the 0.25-delta call minus IV of the 0.25-delta put, same expiry, in vol points.
    - > +1.5 (skew_threshold_vol_pts) gives BULLISH, < -1.5 BEARISH, else NEUTRAL.
- **PRIMARY "trend_plus_skew"**: the bias is the shared direction when trend and skew AGREE. Otherwise it is NEUTRAL.
  - Index put skew is usually negative, so BULLISH readings will be rare. That is a property of the rule as
    defined, not something to fix.
- **Variants.** BULLISH trades STRAP_BULLISH (2 CE + 1 PE); BEARISH trades STRIP_BEARISH (1 CE + 2 PE).
- **NEUTRAL.** neutral_action "skip_or_use_straddle" is read as SKIP: the straddle is STRAT_05.
- **SECONDARY "trend only"**: the bias is the trend reading alone.
- **Report only.** The number of trades that fall on the eve of an EVENTS day.

## Verdict
The H028 rule, on the PRIMARY run only, REALISTIC costs, pooled:
- n < 30 is INCONCLUSIVE.
- PASS needs the CI lower bound > 0, both halves > 0, and every index with n >= 30 above zero.
- Anything else is FAIL -> KILL.

## Addendum (15 Dec 2026): pricing-artifact validation, written AFTER the STRAT_06 primary PASS was seen and BEFORE this check ran
- **The concern.** The 15:00 entry is priced with the PREVIOUS session's closing IV, which is stale by a day. The
  next-morning exit uses the entry day's closing IV. The P&L therefore includes IV changes that happened before
  the entry, and the ATR-vs-breakeven filter may select exactly the days when IV rose intraday.
- **VALIDATION run "validation_close_iv".**
  - The entry decision is identical to the primary: the same stale prices, so the same filter and the same trades.
  - But the entry and the exit are both priced with the next session's anchor: the entry day's own close IV, or the
    open print on an expiry morning. That IV is about 30 minutes after the 15:00 entry: the closest available
    estimate of the price actually payable.
- **Rule.** STRAT_06 (and STRAT_07, for information) keeps its PASS only if the validation run ALSO meets the full
  PASS rule. If not, the primary PASS is a pricing artifact: KILL.
