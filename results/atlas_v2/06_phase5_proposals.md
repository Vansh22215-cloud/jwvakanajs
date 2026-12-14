# ATLAS v2 audit - Phase 5 HARDENING PROPOSALS (RISKY modules only; no code written)

14 Dec 2026. Nothing is implemented until the owner picks items.
- Each picked item ships as its own `audit/<slug>` branch: one bug, a reproducing test first, the full suite green.
- It merges only with the owner's approval.
- `gapgo_v1` paths (fnostocks ban / alert state) are listed separately and need explicit approval.
- Already fixed in Phase 3 (on main): B01a/b, B02, B03, B06.

Effort: S < 1 h, M = 1-3 h, L = more than 3 h or needs an Actions data run.
Risk = the chance the change itself breaks something live.

## A. The six standard hardening items (from the audit spec)

| # | Item | File(s) | Change | Risk | Effort |
|---|---|---|---|---|---|
| A1 | Replace swallowed errors | live.py:79,94 · comp/claude.py:72,84,92,101,229,255,260 · dashboard.py:27,48,55,137 · claude_trader.py:195,201 · tg.py:38 | Fact: 0 bare `except:`, but 25 broad `except Exception` in these RISKY files. Each gets a specific exception, a log line naming the file, and an explicit fallback. A missing file stays a fallback; a corrupt file raises. **Priority: comp/claude.py** - a missing market file gives the competition trader an empty context. | Low | M |
| A2 | Timeouts + retries on every external call | fnostocks.py:107,182 (gapgo path, approval), comp/feed.py:37, comp/gemini.py | Every `requests.get` already has a timeout (checked: none without). Add the bounded retry that `Kite._get` has (B01a pattern) to the feed's instrument download. | Low | S |
| A3 | "No signal today" heartbeat | live.py (index), fnostocks.py (stocks: gapgo) | Index: the trend step already tells "no afternoon trend" at 13:30. Add one end-of-run line from every live.yml task ("stocksloop: 28/28 scans, 0 alerts"), so silence = failure. | Low | S |
| A4 | Abort if charges.yaml lacks a component | algo/options.py (live charges), atlas/costs.py | atlas/costs `_cfg` already raises on a missing key. Live `options.py` has its own hardcoded charges (they agree to the paisa today). Add a CI test asserting options.py == atlas/costs for NSE/BSE buy+sell, so the two can never drift. | None (test only) | S |
| A5 | Abort if the trading calendar has a gap > 30 days | atlas/data/eod.py:45 `trading_days()` | Returns None when unreadable; callers must cope. Raise if the calendar has a gap > 30 calendar days, or if its last day is more than 7 days old, when a run needs it. Keep None only for "still encrypted" in CI. | Low | S |
| A6 | Live-vs-backtest parity test on a fixed day | live.py trend vs trend_options.signal | Phase 3 added `test_trend_late_start...` (cap at 13:25). Extend it to a full fixed-day test: the same 5-min bars go into both and must give the same side and entry. CI-only (data encrypted). | None (test only) | S |

## B. Open bugs in RISKY modules (from the Phase 2 register)

| # | Bug | File | Change | Risk | Effort | Needs |
|---|---|---|---|---|---|---|
| B04 | Expiry-day IV taken from the previous day; buyers favoured | h018 `Pricers`, trend_options | Use the expiry-day open-print IV (H022-R). Then re-run H014 / H019 / H020 / H024 / H025 and **H026** in one pre-registered run. | None live; may change the H014 verdict behind the live rule | L | Actions run; owner decision after |
| B05 | stocksloop holds the single `live` concurrency group for 2.5 h | .github/workflows/live.yml | Give the stocksloop task its own group. Not seen on day 1 (no dispatch collided). | Low | S | - |
| B07 | `next_trading_day` ignores NSE holidays | live.py:176 | Use the archived trading calendar (or the expiry list) instead of the weekday rule. | Low | S | holiday source (the archive has it) |
| B08 | The paper loss cap is fixed at 5% of the starting capital | live.py:39 | Make it 5% of `fund_now()`. | Changes the paper rule | S | **owner decision** |
| B11 | Non-expiry semi-synthetic IV uses that day's close | trend_options:173 | Previous-close IV; fold into the B04 re-run. | None live | (with B04) | Actions |
| B12 | CI stays green if decryption breaks | .github/workflows/ci.yml | Drop `|| true` when CRYPT_KEY is set. | Low (CI only) | S | - |
| B13 | Live paper fills at LTP | live.py:349,380 | 1 tick + 0.5% spread (the competition engine's model). Paper P&L gets more realistic. | Changes paper numbers | S | owner OK |
| B15 | CAPITAL / FUND duplicated | trendfut.py:30, live.py:34, comp/config.py:14 | One config value. | Low | S | - |
| B16 | `market_snap.row()` RSI reads bars after `today` (backfill only) | market_snap.py | Slice the frame to `<= today` before the RSI. The xfail test then passes and is un-marked. | Low | S | - |
| GC | Public-repo safety: no test that committed data/ blobs are ciphertext | tools/gitcrypt.py, ci.yml | A CI test: every tracked `data/**` blob starts with `NSECRYPT1`. | None | S | - |

## C. PROTECTED (gapgo_v1 path): report only, needs explicit approval

| # | Bug | File | Change |
|---|---|---|---|
| B09 | `ban_list()` treats any HTTP failure as 'no bans' | fnostocks.py:178-191 | Return None and print "ban list unknown" in the alert. |
| B10 | An unreadable alert state re-sends today's alerts | fnostocks.py:218-222 | Fail loudly (or keep a `.bak`). |

## Recommended pick (my view)
1. **First, all S, low risk, test-backed:** A1 (comp/claude.py part first), A4, A6, B12, GC, B16, B05.
2. **Then:** B07, A5, A3.
3. **Owner decisions:** B08, B13, and B09/B10 (gapgo).
4. **One Actions research run:** B04 + B11, re-scoring every option hypothesis, H026 included.
