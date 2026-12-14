# ATLAS v2 audit - Phase 5 status (14 Dec 2026)

Owner picked: A1, A4, A6, B12, GC, B16, B05. Combined review branch `audit/merge-P5`.
- Local: 324 passed, 7 skipped.
- CI (decrypted data): run 49245257096, **330 passed, 1 skipped**.

| Item | Branch | Result |
|---|---|---|
| A1 | audit/A1-comp-claude-errors | FIXED. A corrupt competition book.json used to read as "full cash Rs 25,271, no positions": a possible overspend or a second position. It now raises. A missing book is still a fresh start. Unreadable chain CSV / now.json is logged instead of silent. 3 reproducing tests failed before the fix. |
| A4 | audit/A4-charges-parity | GUARD ADDED (no drift found). Competition engine NFO/BFO charges and trendfut futures charges == charges.yaml. |
| A6 | audit/A6-trend-parity | GUARD ADDED. Live trend decision == trend_options.signal on synthetic up/down/flat days and on every real NIFTY day of the last year (CI). Side and index stop match. |
| B12 | audit/B12-ci-decrypt-fail | FIXED. With a wrong key the old step returned 0 and CI went on; the new one fails. With no key (fork PR) it is unchanged. |
| GC | - | NO CHANGE NEEDED. `tests/test_gitcrypt.py::test_committed_data_is_encrypted` already asserts every tracked data/ blob is ciphertext; Phase 1 missed it. |
| B16 | audit/B16-market-snap-lookahead | FIXED. `row()` drops bars after `today`; the strict-xfail lookahead test now passes. |
| B05 | - | **DROPPED after analysis.** live.yml has no schedule triggers; every run is dispatched by tasks that already skip while stocksloop runs (0 collisions or cancellations today). The single `live` group is what serialises writers of stock_alerts.json / stock_paper.json, so splitting it would create a duplicate-alert race. |

Not merged to main: waiting for the owner's approval.
