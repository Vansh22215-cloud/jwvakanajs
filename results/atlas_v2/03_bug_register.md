# Phase 2 - bug register (14 Dec 2026; no production code changed)

Reproducers: `results/atlas_v2/repro/rNN_*.py`. Run each from the repo root with `PYTHONPATH=. python <file>`; r04 also needs `KITE_API_KEY=x`. Each one runs offline on synthetic input. Outputs below were pasted from the run on 14 Dec.

P0 = can lose money / corrupt state / leak secrets / wrong live signal. P1 = silently wrong backtest number, missed real signal, broken daily run. P2 = edge case, missing test. P3 = note.

**P0 count = 1 (limit 5): the audit may continue.**

## Register

### B01 - P0 - CONFIRMED - error handling + state (2.5 / 2.6)
- **Where:** algo/live.py:332-345 (trend watch loop), algo/kite.py:47-60, live.py:432 (`close`).
- **Reproducer:**
  - r04 prints `ConnectionError after 1 attempt(s)`.
  - r02 prints `trend trade status after close(): open`.
  - A connection reset is a real event on Actions: today's telegram run logged 3 "Connection reset by peer" retries.
- **Observed:**
  - The 13:30-15:15 loop calls Kite about every 30 s, roughly 210 calls.
  - `Kite._get` retries only 429 / 5xx. A connection reset or timeout raises and kills the process.
  - The open trend trade then never gets its stop or exit check, and **no exit alert is sent** for a trade the owner may hold with real money.
  - The 15:26 `close()` handles condors only, and the next day's `trend()` never looks at old open trades, so the trade stays `open` forever.
  - That also leaves its loss out of `fund_now` and `brake`.
- **Expected:** transient network errors are retried. An open trend trade is always closed (or flagged to the owner) by 15:26.
- **Blast radius:** live index alerts (exit side); paper fund; drawdown brake.
- **Fix (1 line):** retry connection errors and timeouts in `Kite._get`, AND make `close()` exit any of today's open trend trades with an alert.
- **Needs data:** no.

### B02 - P1 - CONFIRMED - state (2.6)
- **Where:** algo/live.py:186-191 (`load_book` / `save_book`).
- **Reproducer:** r01 prints `load_book() on a corrupt file -> [] | day_pnl: 0` and `after save_book: trades in file = 1 (history had 3)`.
- **Observed:** any read error returns [], so:
  - the daily-loss gate reads Rs 0 (`may_open` passes);
  - the fund resets;
  - the next save rewrites the file with only the new trade, wiping the history.
  - Writes are not atomic (`write_text`).
- **Expected:** a corrupt book aborts loudly. Writes are atomic (temp file + rename).
- **Blast radius:** paper book history, day-loss gate, fund, brake.
- **Fix (1 line):** raise on a corrupt (non-missing) book, and write via a temp file + `os.replace`.
- **Needs data:** no.
- **Severity note:** graded P1, not P0, because it needs an earlier partial write (none seen: the current book is intact).

### B03 - P1 - CONFIRMED - observability (2.10)
- **Where:** algo/tg.py:31-75 (`api`, `send`).
- **Reproducer:** r06 prints `send() -> True | Telegram calls: 2 | every one refused`.
- **Observed:**
  - When Telegram refuses (429 / 4xx / 5xx), `send` still returns True.
  - There is no retry and no log line.
  - A network error raises into `live.tell`, which only prints `telegram failed`.
  - An entry or exit alert can be lost with no trace the owner sees.
- **Expected:** retry with backoff on 429 / 5xx / network errors; return False and log clearly on failure.
- **Blast radius:** every Telegram alert (index, stocks, competition).
- **Fix (1 line):** check `ok`, retry 3x honouring `retry_after`, and return / log the failure.
- **Needs data:** no.

### B04 - P1 - CONFIRMED - lookahead / pricing (2.2)
- **Where:**
  - algo/atlas/research/trend_options.py:164-172;
  - algo/atlas/research/h018.py (`Pricers._get`, the dte == 0 branch);
  - algo/atlas/options/semisynth.py (calendar clock).
- **Reproducer:** `python -m algo.atlas.research.h022` writes the bias table in results/atlas_v2/H022.md. It needs decrypted data, so it runs on Actions (run 49131570803).
- **Observed:**
  - Expiry-day options are priced with the previous day's IV on a calendar clock.
  - Model price / real expiry-day open: 0.59 ATM, 0.38 one step OTM, 0.21 two steps OTM (NIFTY, n 795 days).
  - Premiums are understated, so buyers are favoured. H014 (the evidence for the live trend rule) has 14 of 31 live-set trades on expiry days, and they carry 2/3 of the profit (avg +Rs 1,626 vs +Rs 616 on other days).
- **Expected:** expiry-day IV is anchored to that day's real prices, i.e. the real open print (the H022-R method).
- **Blast radius:**
  - The H014 verdict, and with it the justification of the live rule.
  - H019 ('keep 5%'), H020 and H024 / H025 expiry-day subsets.
- **Fix (1 line):** use the expiry-day open-print IV in `Pricers` / `trend_options` for dte == 0, then re-run H014 / H019 / H020.
- **Needs data:** Actions run (data encrypted here). Final validation against real expiry quotes is due 22-24 Dec.

### B05 - P1 - SUSPECTED - idempotency / concurrency (2.6)
- **Where:** .github/workflows/live.yml:17-19 (`concurrency: group: live, cancel-in-progress: false`).
- **Reproducer:** not yet. Evidence comes from today's first stocksloop run (check at 10:25 IST).
- **Observed (by GitHub's documented rule):**
  - The 2.5-hour `stocksloop` run holds the single `live` group from 10:05 to 12:30.
  - GitHub keeps at most ONE pending run per group, and a newer pending run cancels the older one.
  - So `live` tasks dispatched during the loop queue behind it, and some are cancelled.
- **Expected:** a long loop does not block or cancel other alert tasks.
- **Blast radius:** any live.yml task dispatched between 10:05 and 12:30.
- **Fix (1 line):** a separate concurrency group for stocksloop.
- **Needs data:** today's run list.

### B06 - P1 - CONFIRMED - backtest-live parity (2.11)
- **Where:** algo/live.py:296-303 vs algo/atlas/research/trend_options.py:38-50.
- **Reproducer:** r07 prints `backtest signal: None`, then `live at 13:30: (0, 1.0) | live started 13:45: (1, 1.33)`.
- **Observed:**
  - There are two implementations of the rule, with duplicated constants (0.012) and no parity test.
  - Live uses every bar `<= now - 5 min`, so an Actions start after 13:35 adds bars past 13:25.
  - It can then trade on days the backtest (and the rule) would not, or the reverse.
- **Expected:** the live decision uses bars stamped <= 13:25 only, and a test asserts live == backtest on fixed bars.
- **Blast radius:** live trend entries on late-started days.
- **Fix (1 line):** cap live bars at 13:25 (or call `trend_options.signal`) plus a parity test.
- **Needs data:** no.

### B07 - P2 - CONFIRMED - data / calendar (2.4)
- **Where:** algo/live.py:176-180 (`next_trading_day`).
- **Reproducer:** r05 prints `live next_trading_day(Fri) = 2026-03-16 -> live day? False | backtest ... True`.
- **Observed:** weekends are skipped but NSE holidays are not. The day before a holiday-shifted expiry is missed live, while the backtest (actual next day in the data) counts it.
- **Expected:** use the trading calendar (or the expiry list).
- **Blast radius:** about 2-4 live-rule days a year.
- **Fix (1 line):** use an NSE holiday list / the archived instrument dates.
- **Needs data:** holiday list.

### B08 - P2 - CONFIRMED - risk rules (2.7)
- **Where:** algo/live.py:39 (`MAX_LOSS_TRADE = 0.05 * CAPITAL`).
- **Reproducer:** r08 prints `fund Rs 10,000: cap Rs 1,264 = 12.6% of the fund`.
- **Observed:** the paper loss cap is fixed at 5% of the starting capital, not of the current fund (GOAL.md: 5% of the fund). Real-account alerts do use `real_fund()` (correct).
- **Expected:** a cap that follows `fund_now()`, or an owner decision to keep it fixed.
- **Blast radius:** the paper cap after drawdowns.
- **Fix (1 line):** `MAX_LOSS_TRADE = 0.05 * fund_now(before=today)`, if the owner agrees.
- **Needs data:** no (owner decision).

### B09 - P2 - CONFIRMED - error handling (2.5)
- **Where:** algo/fnostocks.py:178-191 (`ban_list`).
- **Reproducer:** r03 prints `403 page -> set()` and `network error -> set()`.
- **Observed:** no HTTP status check, so a blocked or failed fetch silently means 'no stocks banned'. Since MIS_FROM the ban only gates the options leg (alerts may suggest an option in a banned stock; the broker would reject it).
- **Expected:** on failure, return None and print 'ban list unknown' in the alert.
- **Blast radius:** stock alert text.
- **Fix:** report only. This is the gapgo_v1 path (PROTECTED), so a fix needs owner approval.
- **Needs data:** no.

### B10 - P2 - SUSPECTED - idempotency (2.6)
- **Where:** algo/fnostocks.py:218-222 (alert state `except: st = {}`).
- **Reproducer:** not yet. It needs a corrupt stock_alerts.json and a mocked live().
- **Observed (code):** an unreadable alert state is treated as empty, so today's already-alerted signals can be sent again.
- **Expected:** fail loudly.
- **Blast radius:** duplicate stock alerts.
- **Fix:** report only (PROTECTED path).
- **Needs data:** no.

### B11 - P2 - CONFIRMED (code) - lookahead (2.2)
- **Where:** algo/atlas/research/trend_options.py:173 (non-expiry days: `DayPricer(e_day, ..., d1 close)`).
- **Reproducer:** code reading; the same mechanism is measured in the pricer_validation.md same-day check.
- **Observed:** a 13:30 decision is priced with IV implied from that day's 15:30 close, a value not known at 13:30. Same-day validation error is median 3% (ATM), so the effect is small.
- **Expected:** IV known at entry (the previous close or a live quote).
- **Blast radius:** all semi-synthetic non-expiry results (small).
- **Fix:** document; switch to the previous-close IV in the re-run.
- **Needs data:** no.

### B12 - P2 - CONFIRMED - test hygiene (2.12)
- **Where:** .github/workflows/ci.yml (`gitcrypt.py setup || true`); tests skip when data is encrypted.
- **Reproducer:** here, 6 tests skip. CI shows 1 skip (run 49132007026).
- **Observed:** if decryption breaks, the data tests (test_live, test_optsnap, test_stockscan) skip and CI stays green.
- **Expected:** CI fails when CRYPT_KEY is set but decryption fails.
- **Blast radius:** CI signal.
- **Fix (1 line):** drop `|| true` when the secret is present.
- **Needs data:** no.

### B13 - P2 - CONFIRMED (code) - costs (2.8)
- **Where:** algo/live.py:349-353 and 380-383 (paper P&L at LTP).
- **Reproducer:** code reading.
- **Observed:** paper fills at the last traded price, with no spread or slippage (the competition engine uses depth + 1 tick). Paper P&L is optimistic.
- **Expected:** a fill model matching the competition engine.
- **Blast radius:** the paper fund only.
- **Fix (1 line):** apply 1 tick + 0.5% spread, or record bid / ask.
- **Needs data:** no.

### B14 - P2 - SUSPECTED - survivorship (2.3)
- **Where:** stock 5-min history (stocks.py / stockscan).
- **Reproducer:** not re-run. 00_audit.md gap #4.
- **Observed:** delisted F&O names have no intraday bars, so stock backtests are biased toward survivors (membership itself is point-in-time).
- **Expected:** measure the exposure.
- **Blast radius:** stock setup backtests (gapgo_v1 evidence).
- **Fix:** measure the share of member-days without bars.
- **Needs data:** yes.

### B15 - P3 - note - config (2.9)
- **Where:** algo/trendfut.py:30 (`FUND = 31155`); CAPITAL duplicated in live.py:34 and comp/config.py:14.
- **Observed:** duplicated or stale magic numbers.
- **Fix:** one config value.
- **Needs data:** no.

## Categories with nothing found (and how verified)
- **2.1 Sizing:** `lots_now()` is never 0 or negative (`max(1, …)`, `min(3, …)`) - live.py:87. P&L sign: `sell - buy - charges`, verified in live.py:351. Points vs Rs: lot x premium, verified.
- **2.4 Duplicate bars:** `Kite.candles` drops duplicate timestamps (kite.py:79). Missing candles stay absent, never zero-filled. Timezone: `tz_localize(None)` after parsing keeps IST wall time (kite.py:78); `live.now()` is IST.
- **2.7 Daily-loss reset:** by IST closed-date string (live.py:42-45, `now()` IST). The brake uses the last 10 CLOSED trades (live.py:50-53).
- **2.8 Options charges:** premium-based; the three implementations agree to the paisa (Rs 65.11 NSE / Rs 64.60 BSE, Phase 0).
- **2.9 Secrets:** none in tracked files or history (Phase 0). data/ blobs in HEAD start with the `NSECRYPT` header (checked: NIFTY_day, INDIAVIX_minute; 2,496 data files tracked).
- **2.2 Live lookahead:**
  - live bars are completed only: `today_bars` uses `<= now - 5 min`, demand uses `+60 min <= now`, reader uses completed minutes;
  - all 7 `shift(-n)` / `iloc[i+1]` uses are labels or next-bar entries (Phase 0).
