# Audit Phase 3 - fix status (14 Dec 2026, 12:50 IST)

| Bug | Sev | Branch | Test (fails before, passes after) | State |
|---|---|---|---|---|
| B01a | P0 | audit/B01a-kite-retry-conn-errors | test_get_retries_transient_network_errors, test_get_gives_up_after_bounded_network_retries | **merged to main** (0738d24d) |
| B01b | P0 | audit/B01b-close-orphan-trend | test_close_sweeps_todays_orphan_open_trend_trade | **merged to main** (4bf64220) |
| B02 | P1 | audit/B02-book-corrupt-atomic | test_corrupt_book_raises_instead_of_wiping_history, test_save_book_is_atomic | on branch; combined in audit/merge-B02-B03-B06; **push to main awaiting owner approval** |
| B03 | P1 | audit/B03-tg-send-failure | test_send_retries_refusals_and_reports_failure | same as B02 |
| B06 | P1 | audit/B06-trend-live-parity | test_trend_late_start_uses_only_bars_to_1325_like_the_backtest | same as B02 |
| B05 | P1 | - | - | SUSPECTED, not reproduced (see below) |
| B04 | P1 | - | - | not started; it changes backtest numbers (H014 re-pricing), so it needs a separate pre-registered run |

The combined branch audit/merge-B02-B03-B06 = origin/main + exactly these 4 files: algo/live.py, algo/tg.py, tests/test_live.py, tests/test_tg.py. Full suite: 258 passed, 6 skipped. Each fix has its own branch and commit.

## Live evidence, first stocksloop day (run 49213381766)
- Started 10:05:40; scan step 10:06:23 (warm-up scan 10:06).
- Bar-close scans: **28 of 28** slots, 10:15-12:30. Every one started at bar close +20 s and took ~85 s. No scan errors.
- First alert: SUNPHARMA gap & go. Bar closed 10:20:00, alert recorded 10:20:20 (`lag_seconds` 20, ON_TIME).
- **B03 confirmed live:** `telegram failed: ConnectionError` at ~11:21, from the 11:20 demand/reader step. That message was lost; a retry would have covered it.
- **B05:** no other live.yml run was dispatched during the loop (the hourly and :05 dispatchers skip while the loop runs), so nothing queued or cancelled. The risk stays SUSPECTED and only bites on an ad-hoc dispatch during 10:05-12:30.

## Not done
- No fix touches `gapgo_v1` / fnostocks (B09, B10 need owner approval).
- No order code. No rule, threshold or schedule changes.
