# B14 - survivorship exposure of the stock 5-min cache (audit; daily futures proxy)

Gap day = |open / previous close - 1| >= 0.8%; continuation = sign(gap) x (close / open - 1), near-month stock futures, point-in-time F&O membership. 'Missing' = members not in today's 5-min cache.

| Year | gap member-days | missing share | cache: continuation % | missing: continuation % | missing - cache, pp (5..95% CI) |
|---|---|---|---|---|---|
| 2015 | 9,528 | 49% | -0.201 | -0.186 | +0.014 (-0.114..+0.148) |
| 2016 | 11,190 | 50% | -0.221 | -0.156 | +0.065 (-0.029..+0.159) |
| 2017 | 9,250 | 53% | -0.312 | -0.278 | +0.034 (-0.071..+0.139) |
| 2018 | 13,752 | 52% | -0.503 | -0.569 | -0.066 (-0.181..+0.050) |
| 2019 | 9,193 | 45% | -0.277 | -0.494 | -0.217 (-0.413..-0.032) |
| 2020 | 12,424 | 28% | -0.261 | -0.311 | -0.049 (-0.183..+0.081) |
| 2021 | 9,416 | 30% | -0.160 | -0.228 | -0.068 (-0.165..+0.024) |
| 2022 | 14,890 | 37% | -0.181 | -0.246 | -0.065 (-0.129..+0.003) |
| 2023 | 6,241 | 32% | -0.053 | -0.073 | -0.020 (-0.125..+0.085) |
| 2024 | 9,288 | 29% | -0.079 | -0.193 | -0.114 (-0.215..-0.017) |
| 2025 | 10,035 | 21% | -0.278 | -0.474 | -0.196 (-0.305..-0.089) |
| 2026 | 13,126 | 5% | -0.072 | -0.132 | -0.060 (-0.207..+0.095) |
| all | 128,333 | 35% | -0.209 | -0.307 | -0.098 (-0.149..-0.048) |

**Number that matters:** missing - cache continuation on gap days = -0.098 pp (CI -0.149..-0.048), n = 128,333 gap member-days, 35% missing.

**Reading rule (fixed before the run):** if the CI includes 0, the cache shows no measurable survivorship bias on the gap-and-go direction. If the CI is entirely below 0, dropped stocks continue less, so cache-only gap backtests are flattered by about |difference| x missing share per trade. Above 0: the bias goes the other way (the cache is conservative).

Limits: daily open-to-close only (no 09:15-10:15 hold / consolidation / volume filters, no 2R exit); futures, not cash; a symbol renamed later counts as 'missing'.

## Reading (added after the run; the rule above was fixed before it)
- **Measurable bias, small.** The CI is entirely below 0: stocks that later left F&O continued their gap about 0.10 pp less (open to close) than today's members.
- **Size of the flattering:** about 0.098 pp x 35% missing = **~0.03 pp per gap trade** across 2015-26. That is less than 0.03 pp in 2026 (only 5% missing) and about 0.04 pp in 2019-25.
- The live gap & go book's own figures (e.g. "+0.13% a trade" in 2026) should be read as about 0.03 pp lower for older years. That does not erase them, but it narrows them.
- This is a daily proxy: gapgo_v1's intraday filters (hold, consolidation, volume, 2R exit) select differently, so the true effect on gapgo_v1 can be smaller or larger. Kite keeps no intraday history for delisted names, so this proxy is the best available measure.
- **No rule change follows.** gapgo_v1 is protected, and this is information for the 20-session and monthly reviews.
