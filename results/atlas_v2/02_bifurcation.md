# Phase 1 - bifurcation matrix (13 Dec 2026; no code changed)

Every non-test .py file under algo/ and tools/ (163, incl. 15 package markers), one row each, in exactly one bucket. 'Prod' = in the import closure of a scheduled / dispatched production workflow (live, compfeed, telegram, optsnap, opthist, download, the atlas.yml data crons, gitcrypt / relstore) - 64 modules.
'tN' = number of test files that name the module. The suite: 251 passed / 6 skipped here; **256 passed / 1 skipped on CI** (data decrypted there; ci run 49132007026).

**Read depth:** files marked [read] were read in full or in their live paths this phase. The others were classified from: import graph (AST), workflow references, tests, git history, docstring and pattern scan. Research modules (DEAD) were NOT line-reviewed - they do not run in production; any can be pulled into review on request.

## Counts

| Bucket | Modules |
|---|---|
| BROKEN | 2 |
| SUSPECTED-BROKEN | 2 |
| RISKY | 12 |
| UNTESTABLE-YET | 1 |
| WORKING-UNTESTED | 12 |
| WORKING | 62 |
| DEAD | 72 |

## Matrix (worst bucket first)

| File | Lines | Prod | Tests | Bucket | Evidence / reasoning |
|---|---|---|---|---|---|
| algo/atlas/research/h018.py | 767 | - | 2 | **BROKEN** | `Pricers` has the same expiry-day previous-day-IV anchor and is shared by h022 / h024 / h025 / h019-style runs. Its own H018 verdicts were KILL. |
| algo/atlas/research/trend_options.py | 255 | - | 4 | **BROKEN** | [read run()] The H014 backtest behind the live rule.<br>On expiry day it prices with the PREVIOUS day's IV on a calendar clock.<br>Measured model / real expiry-day open: 0.59 ATM (n 795) (H022.md).<br>Expiry-day trades are 14 of 31 live-set trades and 2/3 of the profit. |
| algo/atlas/research/h019.py | 201 | - | 1 | **SUSPECTED-BROKEN** | Loss-cap sweep on H014 trades ('keep 5%'): expiry-day trades priced by the biased anchor; not re-run. |
| algo/atlas/research/h020.py | 228 | - | 2 | **SUSPECTED-BROKEN** | Buy-vs-sell verdict: live-set and expiry-day trades use the biased anchor (sells under-credited). Not re-run with H022-R pricing. |
| algo/atlas/data/eod.py | 235 | yes | 4 | **RISKY** | `trading_days()` returns None when the calendar is unreadable; callers must handle None. Tests t4. |
| algo/atlas/options/semisynth.py | 44 | - | 0 | **RISKY** | [read] Calendar clock (`t_years` over 365 x 1440 min) with the IV of the given EOD row: correct same-day, biased when a caller carries an IV across a night (see trend_options / h018). No direct unit test. |
| algo/claude_trader.py | 238 | yes | 1 | **RISKY** | `system_daily()` swallows ledger read errors (lines 196, 202). REPORT-ONLY comparison, not a risk gate (Phase 0 hypothesis downgraded). |
| algo/comp/claude.py | 279 | yes | 7 | **RISKY** | Swallowed errors at 73 (chain CSV) and 230 (now.json): a missing market file gives an empty context to the competition trader. |
| algo/dashboard.py | 166 | yes | 1 | **RISKY** | Swallowed error at line 28. End-of-day Telegram dashboard: a silent failure means no dashboard. |
| algo/fnostocks.py | 597 | yes | 4 | **RISKY** | [read: live / ban / alert-state paths] gapgo_v1 path (PROTECTED: report only).<br>• `ban_list()` does not check the HTTP status and returns an empty set on any error, so 'no bans'.<br>• An unreadable alert-state file is replaced by {}, so today's signals can be re-sent. |
| algo/kite.py | 79 | yes | 2 | **RISKY** | [read] Retries only on 429 / 5xx; a connection error or timeout raises without retry. Timeouts are set (60 s). |
| algo/live.py | 566 | yes | 3 | **RISKY** | [read] Live index alerts.<br>• `load_book()` returns [] on ANY read error, and the next `save_book()` then rewrites paper_trades.json with only the new trade: the history is wiped, and the day-loss / fund / brake inputs reset to 0.<br>• `close()` closes only condors, so a trend trade orphaned by a crash or timeout stays `open` forever.<br>• Hardcoded `O.LOT`.<br>• Tests run on CI only (data encrypted here). |
| algo/options.py | 99 | yes | 5 | **RISKY** | `LOT` hardcoded (NIFTY 65, BANKNIFTY 30, SENSEX 20) and read by live.py sizing; the Kite dump's `lot_size` is not used.<br>Charges match atlas/costs to the paisa (Phase 0). |
| algo/optlab/qreport.py | 833 | yes | 1 | **RISKY** | 833 lines; two `return None` swallows (574, 583); descriptive reports only. |
| algo/tg.py | 188 | yes | 1 | **RISKY** | `send` returns None on a non-JSON reply; callers only print. A Telegram outage is silent to the owner. |
| tools/gitcrypt.py | 122 | yes | 1 | **RISKY** | Public-repo safety. No test or CI assertion that committed data/ blobs are ciphertext. CI runs `gitcrypt.py setup || true`, so a failed decrypt only skips the data tests (CI last run: 256 passed, 1 skipped, so it works today). |
| algo/atlas/options/validate.py | 130 | yes | 2 | **UNTESTABLE-YET** | Pricer validation: the expiry-day bucket needs REAL expiry-day intraday quotes (first captures due 22-24 Dec); same-day bucket measured (median abs error 3.0% ATM). |
| algo/atlas/research/regime.py | 46 | - | 0 | **WORKING-UNTESTED** | IVR / IVP / VRP table used by h021-h023; no direct test (tercile tested only via h023). |
| algo/bhav.py | 65 | yes | 0 | **WORKING-UNTESTED** | In the production import closure (options / smile); no test. |
| algo/comp/report.py | 270 | yes | 0 | **WORKING-UNTESTED** | Competition dashboard / ledgers; imported by run.py; no direct test. |
| algo/directional.py | 229 | yes | 0 | **WORKING-UNTESTED** | In the production import closure (imported by 5); no test. |
| algo/download.py | 37 | yes | 0 | **WORKING-UNTESTED** | download.yml + live.history; no test. |
| algo/market_snap.py | 79 | yes | 0 | **WORKING-UNTESTED** | Written every live stock run for Claude's trader; no test. |
| algo/nifty/hod.py | 152 | yes | 0 | **WORKING-UNTESTED** | Production closure via nifty.report / reader; no test. |
| algo/nifty/report.py | 146 | yes | 0 | **WORKING-UNTESTED** | Production closure; no test. |
| algo/nifty/study.py | 136 | yes | 0 | **WORKING-UNTESTED** | Production closure; no test. |
| algo/optlab/latest.py | 28 | yes | 0 | **WORKING-UNTESTED** | optsnap.yml summary; no test. |
| algo/smile.py | 115 | yes | 0 | **WORKING-UNTESTED** | Production closure; rolling(center=True) is across STRIKES, not time (Phase 0); no test. |
| tools/relstore.py | 89 | yes | 0 | **WORKING-UNTESTED** | Encrypted Release-asset store, used by workflows; no test. |
| algo/__init__.py | 0 | yes | 62 | **WORKING** | Package marker. Production. |
| algo/atlas/__init__.py | 3 | - | 30 | **WORKING** | Package marker. |
| algo/atlas/config.py | 15 | yes | 8 | **WORKING** | Production (import closure of a scheduled workflow); tests t8; suite green on CI (256 passed). |
| algo/atlas/costs.py | 79 | - | 1 | **WORKING** | Active research library (import closure of the current atlas research runs h019-h025 / trend_options / validate); not production. Tests t1. |
| algo/atlas/data/__init__.py | 0 | - | 3 | **WORKING** | Package marker. |
| algo/atlas/data/capture.py | 134 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/atlas/data/chain.py | 75 | - | 1 | **WORKING** | Active research library (import closure of the current atlas research runs h019-h025 / trend_options / validate); not production. Tests t1. |
| algo/atlas/data/instruments.py | 137 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/atlas/data/quotes.py | 96 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/atlas/features/__init__.py | 0 | yes | 7 | **WORKING** | Package marker. Production. |
| algo/atlas/features/smc_structure.py | 151 | yes | 5 | **WORKING** | Production (import closure of a scheduled workflow); tests t5; suite green on CI (256 passed). |
| algo/atlas/live/__init__.py | 0 | yes | 6 | **WORKING** | Package marker. Production. |
| algo/atlas/live/freshness.py | 56 | yes | 2 | **WORKING** | Production (import closure of a scheduled workflow); tests t2; suite green on CI (256 passed). |
| algo/atlas/live/smc_tag.py | 40 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/atlas/manage/__init__.py | 0 | - | 2 | **WORKING** | Package marker. |
| algo/atlas/manage/state_machine.py | 200 | - | 1 | **WORKING** | Active research library (import closure of the current atlas research runs h019-h025 / trend_options / validate); not production. Tests t1. |
| algo/atlas/options/__init__.py | 0 | yes | 9 | **WORKING** | Package marker. Production. |
| algo/atlas/options/pricing.py | 56 | yes | 4 | **WORKING** | Production (import closure of a scheduled workflow); tests t4; suite green on CI (256 passed). |
| algo/atlas/research/__init__.py | 0 | - | 19 | **WORKING** | Package marker. |
| algo/atlas/research/ext_back.py | 316 | - | 1 | **WORKING** | Active research library (import closure of the current atlas research runs h019-h025 / trend_options / validate); not production. Tests t1. |
| algo/atlas/research/h021.py | 342 | - | 1 | **WORKING** | Imported by h024 (`months`); tests t1; verdict KILL logged. |
| algo/atlas/research/h022.py | 388 | - | 1 | **WORKING** | H022-R pricing (real expiry-day open) + bias table; tests t2. Imported by h024 (day_paths). |
| algo/atlas/research/h023.py | 117 | - | 1 | **WORKING** | Active research library (import closure of the current atlas research runs h019-h025 / trend_options / validate); not production. Tests t1. |
| algo/atlas/research/h024.py | 372 | - | 1 | **WORKING** | Imported by h025 (orb_signal); tests t4. Verdict KILL logged. |
| algo/atlas/research/h025.py | 131 | - | 1 | **WORKING** | Active research library (import closure of the current atlas research runs h019-h025 / trend_options / validate); not production. Tests t1. |
| algo/atlas/research/liquidity.py | 117 | - | 1 | **WORKING** | Active research library (import closure of the current atlas research runs h019-h025 / trend_options / validate); not production. Tests t1. |
| algo/atlas/research/mgmt_ab.py | 149 | - | 2 | **WORKING** | H012 gapgo management A/B; imported by 5; tests t2. |
| algo/atlas/research/stockopt_vs_cash.py | 191 | - | 1 | **WORKING** | Imported by 7 modules (`lot_of`), run by stocks.yml / atlas.yml; tests t1. |
| algo/atlas/risk/__init__.py | 0 | - | 1 | **WORKING** | Package marker. |
| algo/atlas/risk/guardrail.py | 112 | yes | 1 | **WORKING** | Shadow-mode (log only, never blocks); atlas.yml; tests t1. |
| algo/comp/__init__.py | 1 | yes | 8 | **WORKING** | Package marker. Production. |
| algo/comp/atlas.py | 50 | yes | 2 | **WORKING** | Production (import closure of a scheduled workflow); tests t2; suite green on CI (256 passed). |
| algo/comp/config.py | 48 | yes | 7 | **WORKING** | Production (import closure of a scheduled workflow); tests t7; suite green on CI (256 passed). |
| algo/comp/engine.py | 383 | yes | 3 | **WORKING** | [read lines 1-200] Deterministic rebuild from the tape on every run (idempotent).<br>Orders fill only on snapshots strictly after their time (no lookahead).<br>Caps enforced at fill.<br>Tests t3. |
| algo/comp/feed.py | 317 | yes | 2 | **WORKING** | Production (import closure of a scheduled workflow); tests t2; suite green on CI (256 passed). |
| algo/comp/notify.py | 180 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/comp/opthist.py | 54 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/comp/run.py | 102 | yes | 3 | **WORKING** | Production (import closure of a scheduled workflow); tests t3; suite green on CI (256 passed). |
| algo/comp/trader_b.py | 912 | - | 1 | **WORKING** | Competition gate (CLI). Its swallows are float / delta parse helpers (benign). Tests t1. |
| algo/comp/validate.py | 169 | yes | 2 | **WORKING** | Production (import closure of a scheduled workflow); tests t2; suite green on CI (256 passed). |
| algo/demand.py | 245 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/mis_book.py | 133 | yes | 2 | **WORKING** | Production (import closure of a scheduled workflow); tests t2; suite green on CI (256 passed). |
| algo/nifty/__init__.py | 11 | - | 3 | **WORKING** | Package marker. |
| algo/nifty/context.py | 171 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/nifty/events.py | 303 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/nifty/reader.py | 118 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/nifty/sim.py | 121 | yes | 2 | **WORKING** | Production (import closure of a scheduled workflow); tests t2; suite green on CI (256 passed). |
| algo/opp/__init__.py | 0 | - | 1 | **WORKING** | Package marker. |
| algo/optlab/__init__.py | 0 | - | 2 | **WORKING** | Package marker. |
| algo/optlab/core.py | 90 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/optlab/snap.py | 290 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/optlab/usage.py | 141 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/pattern_paper.py | 123 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/rangebo.py | 312 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/research.py | 383 | yes | 2 | **WORKING** | Production (import closure of a scheduled workflow); tests t2; suite green on CI (256 passed). |
| algo/setups.py | 295 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/stocks.py | 129 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/stockscan.py | 307 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/stocksloop.py | 98 | yes | 1 | **WORKING** | [read] New 12 Dec; tests t4 with a fake clock. First real run Mon 14 Dec: not yet proven live. |
| algo/tips.py | 163 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| algo/trendfut.py | 242 | yes | 1 | **WORKING** | Production (import closure of a scheduled workflow); tests t1; suite green on CI (256 passed). |
| tools/__init__.py | 0 | - | 1 | **WORKING** | Package marker. |
| algo/atlas/data/fetch.py | 68 | - | 1 | **DEAD** | Unreferenced (tested t1). Platform piece never wired in. |
| algo/atlas/data/store.py | 66 | - | 1 | **DEAD** | Only imported by fetch (itself unreferenced). |
| algo/atlas/engine/__init__.py | 0 | - | 4 | **DEAD** | Package of dataview only. |
| algo/atlas/engine/dataview.py | 55 | - | 1 | **DEAD** | Unreferenced (tested t1): the no-lookahead DataView is not used by any strategy / research module. |
| algo/atlas/research/h015.py | 164 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-11); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/atlas/research/h016.py | 152 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-11); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/atlas/research/h018de.py | 392 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-11); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/atlas/research/h018fgh.py | 258 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-11); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/atlas/research/smc.py | 302 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-11); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/calibrate.py | 89 | - | 0 | **DEAD** | Research / one-off (last change 2026-11-28); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/claude_book.py | 175 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-07); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/claude_replay.py | 156 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-07); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/comp/dryrun.py | 71 | - | 0 | **DEAD** | One-off pre-launch dry run (7 Dec); superseded by live competition runs. |
| algo/comp/gemini.py | 420 | yes | 2 | **DEAD** | Disabled: `GEMINI_ENABLED = False` (comp/config.py:18). compfeed still calls `ping` / `trial`. |
| algo/comp/replay.py | 232 | - | 1 | **DEAD** | Replay for Gemini (disabled trader). |
| algo/demandopt.py | 80 | - | 0 | **DEAD** | Research / one-off (last change 2026-11-30); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/discover.py | 318 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-05); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/emafilter.py | 136 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-07); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/emax.py | 47 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/eqbhav.py | 162 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/eql.py | 568 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-05); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/eql_live.py | 82 | - | 1 | **DEAD** | EQL live paper mode: not in any workflow; EQL verdict logged (research_log). |
| algo/eql_report.py | 321 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-05); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/exits.py | 142 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-02); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/ext_aitrader.py | 168 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/ext_emastd.py | 112 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/ext_gapfade.py | 87 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/ext_itb.py | 350 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/ext_maxpain.py | 111 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/ext_odta.py | 266 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/ext_quant.py | 244 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/ext_raahi.py | 197 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/ext_stochst.py | 132 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/ext_straddle.py | 68 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/ext_strangle.py | 191 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/ext_vixstrangle.py | 100 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/lagtest.py | 60 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-01); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/macdx.py | 57 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/nifty/breadth.py | 243 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/nifty/breadth_x.py | 455 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/nifty/combo.py | 139 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/nifty/dims.py | 232 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/nifty/members.py | 152 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/nifty/optcheck.py | 73 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/nifty/retest.py | 163 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/nifty/trendaudit.py | 133 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/nifty/why.py | 199 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/oiwall.py | 86 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/opp/analysis.py | 130 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/opp/engine.py | 58 | - | 4 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t4. |
| algo/opp/index.py | 253 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/opp/stocks.py | 257 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/optconv.py | 61 | - | 0 | **DEAD** | Research / one-off (last change 2026-11-30); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/optlab/capital.py | 94 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/optlab/eod.py | 180 | - | 5 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t5. |
| algo/optlab/intraday.py | 229 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/optlab/ironfly.py | 128 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/optlab/settle_check.py | 104 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/portfolio.py | 103 | - | 0 | **DEAD** | Research / one-off (last change 2026-11-30); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/realtest.py | 229 | - | 0 | **DEAD** | Research / one-off (last change 2026-11-28); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/reversal.py | 182 | - | 0 | **DEAD** | Research / one-off (last change 2026-11-29); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/review_week.py | 77 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/robust.py | 35 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/rsi25.py | 276 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/scalps.py | 217 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-04); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/stockdemand.py | 77 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-02); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/supply.py | 79 | - | 0 | **DEAD** | Research / one-off (last change 2026-11-30); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/sweep_rd.py | 346 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-05); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/trendsensex.py | 92 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/trendval.py | 462 | - | 1 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. Tests t1. |
| algo/trendval_sens.py | 41 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |
| algo/xsec.py | 311 | - | 0 | **DEAD** | Research / one-off (last change 2026-12-06); outside both the production and the active-research import closures (AST); verdict / purpose in research_log or hypothesis_log. Report only, do not delete. |

## Protected list (WORKING - leave alone)

gapgo_v1 path (fnostocks signals / tests/test_gapgo_v1.py - PROTECTED regardless of bucket), comp/engine, comp/config, comp/feed, comp/run, atlas/costs, atlas/config, atlas/options/pricing, atlas/data/{capture,instruments,quotes}, mis_book, stocks, stockscan, stocksloop, atlas/risk/guardrail.

## Phase 0 hypotheses after Phase 1

1. Expiry-day overstatement of H014 - **evidence strengthened**: trend_options.py BROKEN (shared anchor in h018.Pricers).
2. Silent zero on failure - **re-aimed**: claude_trader and trader_b swallows are report / parse only (downgraded). The real one is `live.load_book()` -> [] -> `save_book()` overwrite (history wipe + day-loss gate reads 0).
3. SENSEX lot - **downgraded**: live.py trades only NIFTY / BANKNIFTY; the competition and stock paths take `lot_size` from the live Kite dump. Remaining risk: hardcoded NIFTY 65 / BANKNIFTY 30 in live.py (P2 until a revision).

## Not done in Phase 1
- No bug reproduced or fixed (Phase 2/3).
- The DEAD research modules were classified from metadata, not line-read (stated above).
- comp/engine.py lines 200-383 and fnostocks.py signal internals (gapgo_v1, protected) not line-read.
