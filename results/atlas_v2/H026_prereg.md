# H026 - flipped 30-min level retest + 5-min candle trigger, ATM option BUYING (PRE-REGISTRATION)

Written 14 Dec 2026, BEFORE any result. Source: a discretionary trade the owner's friend took on 14 Dec 2026
(SENSEX 17DEC26 84300 CE). The 30-min resistance was taken out and later retested as support around 84,100-84,200.
A red 5-min candle formed in the zone, and the entry was on the break of its high. My own 5-min data for 14 Dec agrees:
the low was 84,098 at about 12:15, the 12:20 red candle's high was 84,156.5, it broke at about 12:25, and the price
reached 84,442 by 12:40. One trade is an anecdote. This file fixes the rule BEFORE testing it.

Prior evidence (stated up front): the pre-registered NIFTY engine study (algo/nifty/study.py,
results/nifty_engine.md) found that no level-retest / failed-break / sweep event clears costs. Reversal-type events
had no edge even before costs. H026 is narrower: the level must be a 30-min swing that has FLIPPED, and the trigger is
the reversal candle's extreme. Expectation: likely FAIL. It is tested because the owner asked.

## Rule (fixed; no parameter search)
- **Data.** Real 1-min and 5-min index bars (Kite). Option prices are SEMI-SYNTHETIC, exactly as in H024:
  Black-Scholes on the real 1-min index with that day's bhavcopy IV per strike, constant within the day.
  Expiry days use the previous day's IV, the H014 anchor. Periods: NIFTY and BANKNIFTY 2019-01 to the last bar,
  SENSEX 2024-01 to the last bar.
- **30-min levels.** 30-min bars from 09:15, built from the 5-min bars. They cover the previous 10 sessions plus today.
  - A swing high is a bar whose high is above the highs of the 2 bars on each side. It is known only when the 2nd bar
    after it CLOSES. Swing lows are the mirror image.
  - FLIP: after confirmation, the first 30-min CLOSE above a swing high turns it into SUPPORT, from that bar's close.
  - The support is cancelled by a later 30-min close below level - zone (as of that close).
  - Mirror for swing lows: close below = RESISTANCE, cancelled by a close above level + zone.
  - Every level is used only from the time it is known. No future bar is ever read.
- **Zone.** level +/- 0.05 x daily ATR(14), using days before today.
- **Setup, CE.** A completed 5-min bar closing between 09:45 and 14:30 that meets all of these:
  - it is red (close < open);
  - it opens above the level;
  - its low <= level + zone;
  - its close >= level - zone;
  - an active support exists for it.
  - Mirror for PE: a green bar that opens below an active resistance, with high >= level - zone and close <=
    level + zone.
- **Trigger.** Within the next 15 minutes, the 1-min index trades above the setup bar's high (PE: below its low).
  Entry is the option at the OPEN of the following minute, which is conservative against a stop-entry order.
  The setup is cancelled if the stop is hit first, or if the entry would be after 14:45.
- **Stop (index).**
  - CE: min(level - zone, setup low) - 0.02 ATR.
  - PE: max(level + zone, setup high) + 0.02 ATR.
  - The trade is skipped if the risk (entry index - stop) is outside 0.05 to 0.6 ATR.
- **Target (index).** The nearest confirmed 30-min swing high (PE: swing low) that lies between 1R and 4R from the
  entry. If none, 2R. Time exit at 15:15.
  - A stop and a target inside the same minute count as the stop.
  - A gap through a level fills at that minute's open, priced by BS at that index level.
- **Instrument and size.** ATM CE / PE of the nearest expiry, 1 lot of the era.
- **Trade limits.** At most one trade per index, side and day: the first trigger.
- **Costs.** 0.5% spread on each side, plus full Indian option charges (algo/atlas/costs.py).
  Stress test: 1% spread and charges x 1.5.

## Controls and reporting
- **Random-time control (paired).** Same day, index and side. The entry is at a uniformly random 5-min bar close
  between 09:45 and 14:30 (seed 26). It uses the same stop and target DISTANCES in index points and the same pricing.
- **Report.**
  - Rs per trade with a bootstrap 5-95% CI, win rate, max drawdown and the worst trade.
  - The halves 2019-22 / 2023-26, stress, and cost drag.
  - CE vs PE, non-expiry vs expiry days, the paired difference vs the control, and index-only gross R before option
    frictions.
- **Secondary, never selected.** F1 "sideways morning" (09:15-10:15 range < 0.5 ATR), the friend's own context.
- **Verdict (PRIMARY = the whole rule, F0).** INCONCLUSIVE if n < 30. Otherwise PASS only if all of these hold:
  - CI lower > 0;
  - both halves > 0 (SENSEX has only 2024+, so its halves are 2024 / 2025-26);
  - stress > 0;
  - the paired difference vs the random control has a CI lower > 0.
  Anything else = FAIL -> KILL. A PASS makes it a forward-paper candidate only. No live rule and no competition
  change without the owner's approval.
- **Limits.** Prices are semi-synthetic: constant intraday IV, no real intraday quotes before 2026-11. The 14 Dec
  trade itself is after the data's end.
