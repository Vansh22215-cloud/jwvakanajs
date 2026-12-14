# ATLAS v2 audit - Phase 6 HANDOVER (14 Dec 2026)

Spec: "ATLAS CODE AUDIT & HARDENING".
- Every change went through an `audit/<slug>` branch with a reproducing test first, and reached main only with the
  owner's approval.
- No order-placement code was written. `gapgo_v1` was not touched, and no live alert rule changed.
- H014 / H015 / H016 / H017 verdicts are unchanged.
- Suite on main 56a01081: **330 passed, 1 skipped on CI** (decrypted data). It was 256 passed / 1 skipped before the audit.

## 1. What was fixed
There were no PRs: the owner reviews branches, and merges are listed by commit.

| Bug | Severity | Fix | Branch | Reached main |
|---|---|---|---|---|
| B01a | P0 | `Kite._get` retries connection errors / timeouts (bounded) | audit/B01a-kite-retry-conn-errors | 0738d24d |
| B01b | P0 | `close()` sweeps today's orphaned open trend trade at 15:26, with an alert | audit/B01b-close-orphan-trend | 4bf64220 |
| B02 | P1 | A corrupt paper book raises (no history wipe); atomic save | audit/B02-book-corrupt-atomic | 3e4baaf0 |
| B03 | P1 | Telegram: retries 429/5xx/network, returns False and logs on failure | audit/B03-tg-send-failure | 3e4baaf0 |
| B06 | P1 | Live trend uses bars <= 13:25 only (backtest parity on late starts) | audit/B06-trend-live-parity | 3e4baaf0 |
| A1 | P1 | A corrupt competition book raises instead of reading as "full cash, flat"; chain/now.json errors logged | audit/A1-comp-claude-errors | 56a01081 |
| B12 | P2 | CI fails when the key is set but decryption fails | audit/B12-ci-decrypt-fail | 56a01081 |
| B16 | P3 | `market_snap.row` ignores bars after `today` (backfill lookahead) | audit/B16-market-snap-lookahead | 56a01081 |

Guards added (test only, no bug found):
- **A4:** competition / futures charges == charges.yaml.
- **A6:** live trend == `trend_options.signal` on every real NIFTY day of the last year.
- **Phase 4:** 56 scaffold tests over 12 untested modules (coverage 0-46% -> 60-100%).

Research done during the audit: **H026** (the owner's friend's flipped-level retest) was pre-registered and run:
**KILL** on NIFTY / BANKNIFTY / SENSEX. It is worse than a random entry on NIFTY and BANKNIFTY.

## 2. Found but not fixed

| Bug | Severity | Why not fixed |
|---|---|---|
| B04 | P1 | **FIXED 908b1599 (owner-approved 14 Dec); re-runs DONE 14 Dec, no verdict changed (H014 +1,254 -> +1,030 Rs/trade, CI > 0) - results/atlas_v2/b04/README.md.** Expiry-day IV now comes from that day's real open print (`trend_options.ANCHOR=entry`; `legacy` reproduces the registered numbers). Re-runs of H014/H019/H020/H024/H025/H026 write to results/atlas_v2/b04/ (atlas.yml modes b04-*). |
| B11 | P2 | **FIXED 908b1599** with B04: non-expiry days use the previous close's IV. |
| B07 | P2 | **FIXED (owner-approved 14 Dec):** `next_trading_day` skips NSE holidays (config/nse_holidays.json, 2026). Was: `next_trading_day` ignores NSE holidays (about 2-4 rule days a year). Next in line. |
| B08 | P2 | **FIXED a9df7c31 (owner-approved 14 Dec):** paper loss caps = 5% / 10% of the fund at the start of the day; each trade keeps its cap. |
| B13 | P2 | **FIXED f77b44a0 (owner-approved 14 Dec):** paper option fills pay half a 0.5% spread + 1 tick each side. |
| B09 / B10 | P2 | **FIXED 71b0f565 / d500379d (owner-approved 14 Dec, gapgo_v1 path; regression tests unchanged and passing):** unknown ban list is flagged in the alert; a corrupt alert state stops the scan with a Telegram warning. |
| B05 | P1 suspected | **dropped after analysis:** the single `live` queue serialises the stock-file writers. Splitting it would add a duplicate-alert race, and no collision exists (the dispatchers skip during stocksloop). |
| B14 | P2 | **MEASURED 14 Dec:** coverage from X1 (cache = 54-74% of member-days 2015-24); gap-day bias in results/atlas_v2/B14_survivorship.md. |
| B15 | P3 | **FIXED:** trendfut reads the real fund via live.real_fund (stale Rs 31,155 fallback gone); a test pins paper == competition capital. Research CAP constants stay frozen (study parameters). |
| A3 / A5 | - | **FIXED 14 Dec:** every live.yml run ends with a heartbeat (Telegram on failure / errors); a calendar hole raises, and after the calendar ends listed non-holiday weekdays must have an EOD file. |
| remaining `except Exception` | - | 18 broad catches left in dashboard.py, claude_trader.py, fnostocks.py (PROTECTED) and live.py fallbacks. Report / fallback paths, not risk gates. |

## 3. What to test next (ranked)
1. **B04 re-price + re-run** of every option hypothesis, H014 first. It decides whether the live trend rule's evidence survives.
2. **Real expiry-day quotes, 22-24 Dec:** validate the pricer's expiry bucket (`atlas/options/validate.py`, UNTESTABLE-YET).
3. **B07 holiday calendar:** a test with a holiday-shifted expiry.
4. **A5:** a calendar-gap / staleness assertion test for `eod.trading_days`.
5. **`smile.points()` and `tools/relstore` upload paths** (60% / 80% covered): need real bhav samples.
6. **B14:** measure the share of F&O member-days with no stock bars.

## 4. What to monitor (open observability gaps)
- **Telegram failures** are logged ("telegram send FAILED") in the Actions log; a failed or degraded live run now also sends a heartbeat warning (A3) - if Telegram itself is down, only the run log shows it.
- **Heartbeat (A3):** every live.yml run writes 'heartbeat: <task> finished OK' to results/paper_log.md. A day without those lines = the runs did not start.
- **Competition feed.** A corrupt book now stops the checkpoint loudly (A1). If a checkpoint errors, look at results/comp/claude/book.json first.
- **CI.** A decrypt failure now turns CI red (B12); a red CI on a docs push means the key / secret changed.
- **The trend rule:** B04 re-run done (results/atlas_v2/b04/README.md) - evidence survives at +1,030 Rs/trade (was +1,254). Pricer expiry-day check with real quotes 22-24 Dec.
- **Holiday list:** config/nse_holidays.json has 2026 only. Add 2027 when NSE publishes it; until then the code warns and falls back to weekends.

## 5. Bifurcation matrix after the fixes

| Bucket | Before (Phase 1) | After | Moves |
|---|---|---|---|
| BROKEN | 2 | 2 | h018 Pricers, trend_options (B04, open) |
| SUSPECTED-BROKEN | 2 | 2 | h019, h020 (depend on B04) |
| RISKY | 12 | 8 | **out:** kite.py (B01a), tg.py (B03), comp/claude.py (A1), tools/gitcrypt.py (ciphertext test exists + B12). **Stay:** live.py (B07/B08/B13/LOT left; B01b/B02/B06 fixed), eod.py, semisynth.py, claude_trader.py, dashboard.py, fnostocks.py (PROTECTED), options.py, optlab/qreport.py |
| UNTESTABLE-YET | 1 | 1 | atlas/options/validate.py (needs 22-24 Dec quotes) |
| WORKING-UNTESTED | 12 | 0 | all 12 got happy / edge / failure (+ lookahead) tests |
| WORKING | 62 | 78 | +12 from untested, +4 from risky |
| DEAD (research, not in production) | 72 | 73 | + atlas/research/h026.py (KILL) |
