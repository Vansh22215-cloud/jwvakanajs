"""Audit B14 - survivorship exposure of the stock 5-min cache (the gapgo_v1 evidence).

The 5-min cache holds only stocks that are in F&O TODAY (Kite keeps no intraday history for delisted symbols), so
backtests skip stocks that later left F&O. X1 (results/breadth_survivorship.md) measured coverage: 54-74% of
member-days 2015-24. This adds the question that matters for gap & go: do the MISSING members behave differently on
gap days? Daily proxy from the near-month stock futures (data/fno_members.parquet, point-in-time membership):
  gap day   = |open / previous close - 1| >= 0.8% (gapgo_v1's gap filter)
  continuation = sign(gap) * (close / open - 1)   (the daily direction gap & go bets on; no intraday filters)
Compare cache members vs missing members per year; difference CI by day-block bootstrap.
  python -m algo.atlas.research.b14 -> results/atlas_v2/B14_survivorship.md"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ...research import DATA, RESULTS as ROOT_RESULTS
from ..config import RESULTS

GAP = 0.008
SEED = 14


def gap_days(M: pd.DataFrame, cache: set) -> pd.DataFrame:
    M = M.sort_values(["symbol", "day"]).copy()
    M["pc"] = M.groupby("symbol")["close"].shift(1)
    M = M[M.pc.notna() & (M.open > 0) & (M.close > 0)]
    M["gap"] = M.open / M.pc - 1
    g = M[M.gap.abs() >= GAP].copy()
    g["cont"] = np.sign(g.gap) * (g.close / g.open - 1) * 100       # % in the gap's direction
    g["incache"] = g.symbol.isin(cache)
    g["year"] = pd.to_datetime(g.day).dt.year
    return g[["symbol", "day", "year", "gap", "cont", "incache"]]


def diff_ci(g: pd.DataFrame, n=2000):
    """Missing minus cache mean continuation (pp), bootstrap over DAYS (both groups resampled by the same days)."""
    by = g.groupby(["day", "incache"]).cont.agg(["sum", "count"]).unstack("incache").fillna(0)
    if True not in by["sum"] or False not in by["sum"]:
        return np.nan, np.nan, np.nan
    s1, c1, s0, c0 = by["sum"][True].values, by["count"][True].values, by["sum"][False].values, by["count"][False].values
    rng = np.random.default_rng(SEED)
    k = rng.integers(0, len(by), (n, len(by)))
    with np.errstate(invalid="ignore", divide="ignore"):
        d = s0[k].sum(1) / c0[k].sum(1) - s1[k].sum(1) / c1[k].sum(1)
    point = s0.sum() / c0.sum() - s1.sum() / c1.sum()
    return point, np.nanpercentile(d, 5), np.nanpercentile(d, 95)


def report(g: pd.DataFrame) -> str:
    L = ["# B14 - survivorship exposure of the stock 5-min cache (audit; daily futures proxy)", "",
         f"Gap day = |open / previous close - 1| >= {GAP:.1%}; continuation = sign(gap) x (close / open - 1), "
         "near-month stock futures, point-in-time F&O membership. 'Missing' = members not in today's 5-min cache.", "",
         "| Year | gap member-days | missing share | cache: continuation % | missing: continuation % | "
         "missing - cache, pp (5..95% CI) |", "|---|---|---|---|---|---|"]
    for y, gy in list(g.groupby("year")) + [("all", g)]:
        p, lo, hi = diff_ci(gy)
        c, m = gy[gy.incache].cont.mean(), gy[~gy.incache].cont.mean()
        L.append(f"| {y} | {len(gy):,} | {(~gy.incache).mean():.0%} | {c:+.3f} | {m:+.3f} | "
                 f"{p:+.3f} ({lo:+.3f}..{hi:+.3f}) |")
    p, lo, hi = diff_ci(g)
    L += ["", f"**Number that matters:** missing - cache continuation on gap days = {p:+.3f} pp "
          f"(CI {lo:+.3f}..{hi:+.3f}), n = {len(g):,} gap member-days, {(~g.incache).mean():.0%} missing.", "",
          "**Reading rule (fixed before the run):** if the CI includes 0, the cache shows no measurable survivorship bias "
          "on the gap-and-go direction. If the CI is entirely below 0, dropped stocks continue less, so cache-only "
          "gap backtests are flattered by about |difference| x missing share per trade. Above 0: the bias goes the "
          "other way (the cache is conservative).", "",
          "Limits: daily open-to-close only (no 09:15-10:15 hold / consolidation / volume filters, no 2R exit); "
          "futures, not cash; a symbol renamed later counts as 'missing'."]
    return "\n".join(L) + "\n"


def main():
    M = pd.read_parquet(DATA / "fno_members.parquet")
    cache = set((ROOT_RESULTS / "stock_cache_symbols.txt").read_text().split())
    g = gap_days(M, cache)
    (RESULTS / "B14_survivorship.md").write_text(report(g))
    print(report(g))


if __name__ == "__main__":
    main()
