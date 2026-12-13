"""H023 - does IV rank / VRP select SELLING (high) vs BUYING (low)? Pure analysis of the H020, H021, H022 and H024
trade files (pre-registration: results/atlas_v2/H021_H025_prereg.md). Regime values are those known at entry:
the entry day's close for H021 (entry at the close), the PREVIOUS trading day's close for the intraday tests.
  python -m algo.atlas.research.h023 -> results/atlas_v2/H023.md"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..config import RESULTS
from . import regime as R

SPLIT = 2023


def _prev_regime(days: pd.Series, reg: pd.DataFrame) -> pd.DataFrame:
    """Regime row of the last trading day BEFORE each day."""
    r = reg.dropna(subset=["ivr"]).copy()
    r.index = pd.to_datetime(pd.Index(r.index))
    d = pd.to_datetime(days)
    pos = r.index.searchsorted(d, side="left") - 1
    out = r.iloc[np.clip(pos, 0, len(r) - 1)][["ivr", "vrp"]].reset_index(drop=True)
    out.loc[pos < 0] = np.nan
    return out


def datasets(reg: pd.DataFrame) -> dict:
    """{name: (DataFrame with net, year, ivr, vrp; predicted direction: +1 sell wants high, -1 buy wants low)}."""
    D = {}
    f = RESULTS / "H021_trades.csv.gz"
    if f.exists():
        t = pd.read_csv(f)
        p = t[(t.ix == "NIFTY") & (t.struct == "IC") & (t.delta == 0.20) & (t.wing == 200) & (t.stop == 2.0) &
              (t.exit == "before_expiry")]
        for prog, g in p.groupby("prog"):
            D[f"H021 NIFTY {prog} iron condor (sell)"] = (g[["net", "year", "ivr", "vrp"]], 1)
    f = RESULTS / "H022_trades.csv.gz"
    if f.exists():
        t = pd.read_csv(f)
        if "pricing" in t:
            t = t[t.pricing == "open"]
        g = t[(t.ix == "NIFTY") & (t.struct == "IF") & (t.entry == "09:20") & (t.exit == "15:15") & (t.stop == 0.5)]
        D["H022-R NIFTY expiry-day iron fly (sell)"] = (g[["net", "year", "ivr", "vrp"]], 1)
    f = RESULTS / "H024_orb.csv.gz"
    if f.exists():
        t = pd.read_csv(f)
        g = t[(t.ix == "NIFTY") & (t.rng == 30) & (t.stop == 0.3) & (t.tgt == 0.6) & (~t.flip.astype(bool))]
        g = g.reset_index(drop=True)
        D["H024 NIFTY ORB-30 buy (no filter)"] = (pd.concat([g[["net", "year"]], _prev_regime(g.day, reg)], axis=1), -1)
    f = RESULTS / "H020_trades.csv.gz"
    if f.exists():
        t = pd.read_csv(f)
        g = t[t["set"] == "ctrl"].reset_index(drop=True)
        g = g.assign(net=g.net_S1 - g.net_B1)
        D["H020 coin-flip: SELL 1-ITM minus BUY 1-ITM (paired)"] = (
            pd.concat([g[["net", "year"]], _prev_regime(g.day, reg)], axis=1), 1)
    return D


def top_minus_bottom(x_top, x_bot, n=5000, seed=23):
    a, b = np.asarray(x_top, float), np.asarray(x_bot, float)
    if len(a) < 2 or len(b) < 2:
        return np.nan, (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    d = a[rng.integers(0, len(a), (n, len(a)))].mean(1) - b[rng.integers(0, len(b), (n, len(b)))].mean(1)
    return a.mean() - b.mean(), tuple(np.percentile(d, [5, 95]))


def analyse(g: pd.DataFrame, col: str, direction: int) -> dict:
    g = g.dropna(subset=[col, "net"])
    if len(g) < 30:
        return dict(n=len(g), verdict="INCONCLUSIVE (n < 30)")
    q = g[col].quantile([1 / 3, 2 / 3]).to_numpy()
    lab = np.where(g[col] <= q[0], "low", np.where(g[col] <= q[1], "mid", "high"))
    m = {k: g.net[lab == k].mean() for k in ("low", "mid", "high")}
    d, ci = top_minus_bottom(g.net[lab == "high"], g.net[lab == "low"])
    halves = []
    for h in (g.year < SPLIT, g.year >= SPLIT):
        hh, ll = g.net[h.to_numpy() & (lab == "high")], g.net[h.to_numpy() & (lab == "low")]
        halves.append(hh.mean() - ll.mean() if len(hh) and len(ll) else np.nan)
    pred_ok = (ci[0] > 0) if direction > 0 else (ci[1] < 0)
    same = all(np.isfinite(h) and np.sign(h) == direction for h in halves)
    v = "USEFUL selector" if pred_ok and same else ("OPPOSITE of prediction" if (ci[1] < 0 if direction > 0 else
                                                                                  ci[0] > 0) else "no effect")
    return dict(n=len(g), low=m["low"], mid=m["mid"], high=m["high"], d=d, lo=ci[0], hi=ci[1], h1=halves[0],
                h2=halves[1], cut=q, verdict=v)


def report(D: dict) -> str:
    L = ["# H023 - IV rank / VRP as a selector for selling vs buying (pre-registered; analysis of earlier trades)", "",
         "Terciles of each test's own trades by IVR (India VIX rank in its 252-day range) and by VRP (VIX - 20-day "
         "realised NIFTY vol). 'Useful' = top-minus-bottom CI excludes 0 in the predicted direction (selling: "
         "high > low; buying: low > high) AND the same sign in 2019-22 and 2023-26.", "",
         "| Test | Regime | n | low third Rs | mid | high third | high - low (5..95% CI) | 2019-22 / 2023-26 | "
         "predicted | verdict |", "|---|---|---|---|---|---|---|---|---|---|"]
    for name, (g, direction) in D.items():
        for col in ("ivr", "vrp"):
            a = analyse(g, col, direction)
            if "low" not in a:
                L.append(f"| {name} | {col.upper()} | {a['n']} | | | | | | | {a['verdict']} |")
                continue
            L.append(f"| {name} | {col.upper()} | {a['n']} | {a['low']:+,.0f} | {a['mid']:+,.0f} | {a['high']:+,.0f} | "
                     f"{a['d']:+,.0f} ({a['lo']:+,.0f}..{a['hi']:+,.0f}) | {a['h1']:+,.0f} / {a['h2']:+,.0f} | "
                     f"{'high > low' if direction > 0 else 'low > high'} | {a['verdict']} |")
    return "\n".join(L + [""])


def main():
    reg = R.table()
    md = report(datasets(reg))
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "H023.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
