# ATLAS v2 audit - Phase 4 test scaffold (WORKING-UNTESTED modules)

Branch `audit/phase4-tests` (from origin/main 3e4baaf0). Tests only; zero source changes. One commit per module.
Full suite: **312 passed, 6 skipped, 1 xfailed** (was 256 passed, 6 skipped). Synthetic data + mocks only; no network.

| Module | Test file | Happy | Edge | Failure | Lookahead | Coverage before -> after |
|---|---|---|---|---|---|---|
| algo/atlas/research/regime.py | test_audit_regime.py | Y | Y | Y | Y (signal) | 46% -> 96% |
| algo/bhav.py | test_audit_bhav.py | Y | Y | Y | n/a | 28% -> 100% |
| algo/comp/report.py | test_audit_comp_report.py | Y | Y | Y (+HTML escaping) | n/a | 98% -> 99% (*) |
| algo/directional.py | test_audit_directional.py | Y | Y | Y | Y (intraday, daily, walk-forward) | 8% -> 86% |
| algo/download.py | test_audit_download.py | Y | Y | Y | n/a | 0% -> 96% |
| algo/market_snap.py | test_audit_market_snap.py | Y | Y | Y | Y - **xfail, B16** | 12% -> 100% |
| algo/nifty/hod.py | test_audit_nifty_hod.py | Y (+main end-to-end) | Y | Y | Y (features at close) | 17% -> 99% |
| algo/nifty/report.py | test_audit_nifty_report.py | Y | Y | Y | n/a (report) | 0% -> 95% |
| algo/nifty/study.py | test_audit_nifty_study.py | Y (+build end-to-end) | Y | Y | Y (selection train-only) | 18% -> 95% |
| algo/optlab/latest.py | test_audit_optlab_latest.py | Y | Y | Y | n/a | 0% -> 94% |
| algo/smile.py | test_audit_smile.py | Y | Y | Y | Y (walk-forward year table) | 19% -> 60% |
| tools/relstore.py | test_audit_relstore.py | Y | Y | Y (fake gh) | n/a | 0% -> 80% |

Before = existing suite on origin/main; after = existing + audit tests (pytest-cov, statement coverage).
(*) comp/report.py was already 98% covered indirectly by tests/test_comp*.py: the Phase 1 bucket was wrong for it
(no direct unit tests, but exercised). Reclassify as WORKING in the post-fix matrix.

## New finding

- **B16 (P3, no live impact)** - `algo/market_snap.py` `row()` computes `rsi5m` over the last 60 closes of the WHOLE
  frame, not of bars <= `today`; a backfill over a frame that extends past `today` leaks later bars into that row.
  Live frames end at "now", so live alerts are unaffected. Proof: `test_lookahead_bars_after_today_must_not_change_row`
  (xfail strict). Not fixed (Phase 4 is tests-only); candidate for Phase 5.

## Documented behaviours (not bugs, pinned by tests)

- nifty/hod `auc()` with one class returns non-finite (undefined), not a fake score.
- nifty/report `report()` writes `nifty_cells.csv.gz` before failing on a missing baseline parquet (partial output).
- comp/report `metrics()` raises on an equity row missing `unrealised` (fails loudly).
- smile.points() (60%) needs real bhav option data: left uncovered rather than fabricated.
