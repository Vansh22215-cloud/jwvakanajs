# Phase 0 - reconnaissance (13 Dec 2026, read-only; no code changed)

Spec: owner's "ATLAS CODE AUDIT & HARDENING" (CLAUDE.md, 13 Dec). Branch `audit/phase0-recon` (not main).

## Inventory
- **227 .py files**:
  - algo/ 66 top level;
  - algo/comp 15;
  - algo/nifty 17;
  - algo/optlab 11;
  - algo/opp 5;
  - algo/atlas 46 (research 20, data 8);
  - tests 64;
  - tools 3.
- **Test suite:** 257 collected; 251 pass and 6 skip (last run 13 Dec, before the H023 log commit).
- **47 modules have no test file that names them** (rough grep).
  - Most are research or one-off ports: ext_*, nifty/*, discover, scalps.
  - Live-path members of that list: `stockdemand` (stocks.yml), `download`, `lagtest`, `market_snap`, `xsec` (stocks.yml), `optlab/latest`.
  - Also on the list: `atlas/options/semisynth.py`, which is tested only indirectly.
- **Dependencies:** requirements.txt has 9 packages, all `>=` floors with **no upper pins and no lock file**.
  - A pandas 3.x or numpy 3.x release can change behaviour on the next Actions run with no code change.
- **Workflows (11):**
  - live (alerts),
  - stocks,
  - compfeed (competition tape and books),
  - atlas (research modes, instrument archive and capture),
  - optsnap,
  - opthist,
  - download,
  - login (Kite),
  - telegram,
  - encrypt,
  - ci.
  - Schedules are Actions cron plus claude.ai scheduled tasks that dispatch live.yml.

## Secret surface
- **Tracked config:** 4 YAML files (config/atlas) and 7 JSON files (config/). Results JSON files are ledgers.
- **Scan for key, token, password and client-ID literals, plus Telegram/AWS/GitHub token shapes, over all tracked non-data files: 0 hits.**
- **History scan:** the owner's Dhan CLIENT_ID literal was never committed. No .env or *secret* path appears in history.
- **data/** is encrypted in git (tools/gitcrypt.py, key = KITE_API_SECRET). Release assets are encrypted (tools/relstore.py).
  - **Risk:** if the clean filter fails or is bypassed, plaintext market data lands in a PUBLIC repo. There is no pre-commit or CI assertion that the committed data/ blobs are ciphertext. Listed as a risk file below.
- **Result: no SEV-0-SECRET found.**

## Pattern scan (algo/ + tools/)
| Pattern | Count | Notes |
|---|---|---|
| TODO / FIXME / HACK / XXX, NotImplementedError, bare `except:` | 0 | |
| `except Exception:` | 61 | |
| `except Exception as e:` | 38 | |
| Handler body is only pass / continue / return None | 21 | Live-path ones: fnostocks.py:472, 592; claude_trader.py:196, 202; comp/claude.py:73, 230; comp/trader_b.py:115, 141; comp/gemini.py; tg.py:39 |
| `time.sleep(` | 18 | |
| `os.getenv` / `environ.get` | 19 | |
| `.shift(-n)` | 5 | All checked: labels / forward returns (stockdemand.py:39, discover.py:90, smc.py:205, opp/stocks.py:118) or an "honest" flag (ext_quant.py:120 star pattern, `honest=True` delays entry a bar). **No live signal path uses it.** |
| `.iloc[i+1]` | 1 | ext_itb.py:168: next-bar open entry (correct). |
| `rolling(center=True)` | 1 | smile.py:80: IV-smile smoothing across strikes, not time. |

## Existing audit (00_audit.md, 11 Dec): 2 claims checked independently
1. **"Charges coded in 3 places, no config"**
   - **Now STALE.** config/atlas/charges.yaml exists and atlas/costs.py raises if a component is missing.
   - The 3 option implementations still exist, but they agree to the paisa on a fixed trade (buy 6,500 / sell 7,800 premium):

     | Implementation | NSE | BSE |
     |---|---|---|
     | comp/config.fill_charges | Rs 65.11 | Rs 64.60 |
     | atlas/costs.charges | Rs 65.11 | Rs 64.60 |
     | options.charges | Rs 65.11 | - |

   - Stock / futures paths still use flat 0.08% (stocks.py:63, xsec.py:39, stockscan.py:36): a separate model, not reconciled.
2. **"Instrument dump thrown away daily"**
   - **Fixed in code.** algo/atlas/data/instruments.py runs from atlas.yml (step "Archive instruments + capture options", line 179).
   - Not verified here: that the schedule fires every session.

## 10 highest-risk files
| # | File | Why |
|---|---|---|
| 1 | algo/live.py (566 lines) | The live alert path (trend rule, sizing, 5% cap, Telegram).<br>Separate implementation from the backtest that justifies it (atlas/research/trend_options.py); no fixed-input parity test.<br>Uses `options.LOT` (see #10).<br>`max(1, …)` lots: never 0 lots, so the cap can be exceeded if the fund falls. |
| 2 | algo/comp/engine.py | Competition fills, MAX_LOSS_TRADE / MAX_LOSS_DAY enforcement, day_real keyed by timestamp date.<br>JSON state; concurrent runs (compfeed backup crons at 09:10 / 11:45 / 18:15) could double-apply. |
| 3 | algo/comp/trader_b.py (912 lines, largest) | ATLAS's competition trader logic.<br>2 handlers return None silently (115, 141): a quote failure becomes "no trade" with no trace. |
| 4 | algo/fnostocks.py | Live stock scan around gapgo_v1 (protected).<br>Cache added 12 Dec.<br>Swallowed exceptions at 472 (option candles) and 592 (ban list): a failed ban-list fetch silently means "no ban". |
| 5 | algo/stocksloop.py | New 12 Dec, first live run Monday 14 Dec.<br>Loop timing, subprocess demand runs, git push from a loop.<br>Dispatch interplay with 4 scheduled tasks; only unit-tested with a fake clock. |
| 6 | algo/claude_trader.py | Live (live.yml:79).<br>Daily P&L is built from JSON with `except Exception: pass` (196, 202): a corrupt or missing ledger silently makes the day's loss 0, so a daily-loss gate would pass. |
| 7 | algo/atlas/options/semisynth.py | Prices every semi-synthetic option backtest.<br>Calendar clock plus previous-day IV understates expiry-day premiums (CONFIRMED 13 Dec: model / real open = 0.59 ATM, 0.21 two strikes OTM, n 795).<br>No direct unit test. |
| 8 | algo/atlas/research/trend_options.py | The H014 backtest that keeps the live rule alive.<br>Its expiry-day trades (14 of 31, 2/3 of the profit) are priced by #7. |
| 9 | tools/gitcrypt.py (+ relstore.py) | Public-repo safety depends on it.<br>A silent failure means plaintext data/ in public git history, which cannot be undone without a force-push (which is denied here). |
| 10 | algo/options.py | `LOT = {SENSEX: 20}` hardcoded, with the comment "SENSEX 25 for expiries from Jan 2027".<br>Live.py and 10 modules read it: rupee P&L and the 5% cap on SENSEX alerts will be 20% understated once Jan-2027 contracts are traded (late Dec 2026). |

## Top 3 hypotheses for Phase 2
1. **The live rule's backtest is overstated on expiry days (P1, partly CONFIRMED).** The pricer bias is measured; the size of H014's overstatement is not yet. The test is to re-price H014's expiry-day trades with real-open IV.
2. **Silent zero / empty on failure in live paths (P0/P1 suspected).** Several swallowed exceptions turn data failures into "no signal / no loss / no ban" with no log: claude_trader 196/202, fnostocks 592, trader_b 115/141. The test is to feed a corrupt ledger or a failing fetch and check the result and the log.
3. **Date-triggered lot-size error (P0 suspected).** options.LOT SENSEX = 20 against 25 for Jan-2027 expiries, with no lookup from the archived instrument dump. The test: a SENSEX contract expiring Jan 2027 gets lot 20 in live.py sizing and cap.

## Estimated scope (guess; Phase 1 will refine)
| Bucket | Estimate | Content |
|---|---|---|
| WORKING | ~35 | atlas core, comp engine / config, costs, gapgo_v1 tests |
| WORKING-UNTESTED | ~15 | live-path helpers listed above |
| BROKEN | 1-3 | semisynth expiry clock; likely SENSEX LOT |
| SUSPECTED-BROKEN | ~5 | swallowed-exception paths |
| UNTESTABLE-YET | ~5 | anything needing real expiry-day intraday quotes (from 22-24 Dec) |
| DEAD | ~60 | rejected research / ext_* ports (report only) |
| RISKY | ~10 | |

Total to classify: 160 non-test .py files.
