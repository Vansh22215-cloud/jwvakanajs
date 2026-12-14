# Audit B04/B11 re-run - option studies with IV known at entry (14 Dec 2026)

**What changed (commit 908b1599, owner-approved 14 Dec).** The semi-synthetic pricer now uses only prices known at entry:
- expiry days: IV from that day's REAL open print plus the index open (B04). Before, it used the previous day's IV, which put expiry-day premiums at 0.21-0.59x of the real open.
- other days: IV from the previous trading day's close (B11). Before, it used that day's 15:30 close.

**How it ran.** atlas.yml modes `b04-h014` ... `b04-h026`, all on main at aa1b736f: runs 49265791526, 49265795181, 49265798531, 49265801986, 49265805868, 49265809416, all successful.
- The files in this folder are the new outputs.
- The registered result files in results/atlas_v2/ are unchanged (pre-audit pricing; reproducible with ATLAS_ANCHOR=legacy).
- The report text in the new H014 / H024 files still describes the old pricing: the wording was fixed after the run (trend_options / h024 now print the method in use).

## Verdicts: none changed

| Study | Registered verdict | Re-run verdict | Number that matters: registered -> re-run |
|---|---|---|---|
| **H014** live trend rule as options | PARK-INCONCLUSIVE (pricer gate) | same | **Rs +1,254 -> +1,030/trade** (CI +590..+1,501), n 142; both halves still > 0 (2023-26 CI +376..+1,620); stress +938. Expiry-day trades +1,575 -> +904. |
| H019 loss-cap sweep | PARK-INCONCLUSIVE, keep the 5% cap | same | live 5%: +1,254 -> +1,030; winner 4%: +999 -> +897, not proven better than 5% |
| H020 buy vs sell | buying the live leg >= selling | same direction | live book +1,234 -> +673 (CI -164..+1,554), n 29 -> 22; owner's book minus live: -410 -> -84 (CI -206..+14) |
| H024 ORB buying + BTST | FAIL -> KILL | FAIL -> KILL | ORB-30 F4 primary -252 -> -327/trade; expiry days -461 |
| H025 debit spreads vs naked | naked better; spreads not better | same (live set now INCONCLUSIVE, n 24 < 30) | naked live +1,072 -> +980 (CI +110..+1,866) |
| H026 friend's retest pattern | FAIL -> KILL | FAIL -> KILL | BANKNIFTY -205 -> -262/trade; NIFTY / SENSEX still < 0 |

## Reading
- **The live trend rule's evidence survives.** The edge shrinks by about 18% (+1,254 -> +1,030 per trade) and the expiry-day advantage mostly goes away (+1,575 -> +904, now level with pre-expiry days at +914). It stays positive with CIs above zero overall and in both halves.
- **Option-buying studies lost 50-500 Rs/trade**, as B04 predicted (premiums had been understated). No KILL turns into a PASS, and no PASS turns into a KILL.
- **H020:** the live book's per-trade figure roughly halves on its smaller NIFTY set (n 22, CI crosses 0). The NIFTY-only subset is too small to decide on.
- Skips: H014 1 signal (no previous-day anchor). Every expiry day in the archive had an open print.
- **No rule, alert or competition change follows.** The live trend rule continues unchanged.
