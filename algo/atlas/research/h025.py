"""H025 - vertical DEBIT spreads vs naked option buying for directional views (pre-registration:
results/atlas_v2/H021_H025_prereg.md). SEMI-SYNTHETIC prices (H014 pricer), H020 trade engine: same entry, index
stop, 15:15 exit and Rs 1,264 net loss cap for every structure.
Signal sets: live H014 NIFTY days, all-days trend, coin-flip control (13:30 entry), and ORB-30 (H024) signals
(entry = the minute after the breakout bar, index stop = the opposite side of the opening range).
  python -m algo.atlas.research.h025 -> results/atlas_v2/H025.md / H025_trades.csv.gz"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..config import RESULTS
from . import h020 as H20
from . import trend_options as T
from .h024 import orb_signal
from .stockopt_vs_cash import lot_of

STRUCTS = ("B1", "D1", "D2", "SP")
NAME = {"B1": "naked BUY 1-ITM (live)", "D1": "debit spread: buy 1-ITM / sell 1-OTM",
        "D2": "debit spread: buy ATM / sell 4 strikes OTM", "SP": "credit spread (H020 reference)"}
SPLIT = 2023


def orb_set(data=None, months=None, spread=T.SPREAD, cost_mult=1.0, minutes=30) -> pd.DataFrame:
    from .h018 import Pricers
    m1, m5 = data if data else T.load_index("NIFTY")
    m1, m5 = m1[m1.index >= T.START["NIFTY"]], m5[m5.index >= T.START["NIFTY"]]
    days = sorted(set(m5.index.date))
    g5 = {d: g for d, g in m5.groupby(m5.index.date)}
    Pz = Pricers("NIFTY", m1, days, months)
    rows = []
    for day in days:
        s = orb_signal(g5[day], minutes)
        if not s:
            continue
        got = Pz.get(day)
        if got is None:
            continue
        pr, exps, d1 = got
        sig = dict(side=s["side"], c=s["c"], t_entry=s["t_entry"], idx_stop=s["lo"] if s["side"] > 0 else s["hi"])
        atm = round(s["c"] / H20.STEP) * H20.STEP
        row = pr.contract(exps[0], atm, "CE")
        if row is None or not np.isfinite(lot_of(row._asdict())[0]):
            continue
        out = H20.trade_struct("NIFTY", day, d1, sig, pr, exps[0], row._asdict(), spread, cost_mult,
                               structs=STRUCTS)
        if "skip" in out:
            continue
        rows.append(dict(index="NIFTY", day=str(day), year=day.year, side=s["side"],
                         dte=(pd.Timestamp(exps[0]) - pd.Timestamp(day)).days, **out))
    t = pd.DataFrame(rows)
    if t.empty:
        return t
    return t[t[[f"net_{c}" for c in STRUCTS]].notna().all(axis=1)].reset_index(drop=True)


def boot_pair(a, b, n=5000, seed=25):
    """Bootstrap (same resampled days) of mean(a - b) and of mean/std(a) - mean/std(b)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 3:
        return (np.nan,) * 3, (np.nan,) * 3
    idx = np.random.default_rng(seed).integers(0, len(a), (n, len(a)))
    A, B = a[idx], b[idx]
    d = (A - B).mean(1)
    sa, sb = A.std(1, ddof=1), B.std(1, ddof=1)
    r = A.mean(1) / np.where(sa > 0, sa, np.nan) - B.mean(1) / np.where(sb > 0, sb, np.nan)
    return tuple(np.percentile(d, [5, 50, 95])), tuple(np.nanpercentile(r, [5, 50, 95]))


def block(t: pd.DataFrame, s: pd.DataFrame, title: str) -> list[str]:
    L = [f"### {title} (n = {len(t)})", "",
         "| Structure | Rs/trade (5..95% CI) | std | mean/std | win % | max DD | worst | avg debit (+)/credit (-) | "
         "minus naked, Rs (CI) | minus naked, mean/std (CI) | 2019-22 / 2023-26 diff | stress | verdict |",
         "|" + "---|" * 13]
    b1 = t["net_B1"].to_numpy(float)
    verdicts = {}
    for c in STRUCTS:
        x = t[f"net_{c}"].to_numpy(float)
        sd = x.std(ddof=1) if len(x) > 1 else np.nan
        m, r = boot_pair(x, b1)
        d = x - b1
        h1, h2 = d[(t.year < SPLIT).to_numpy()], d[(t.year >= SPLIT).to_numpy()]
        if c == "B1":
            v = "-"
        elif len(x) < 30:
            v = "INCONCLUSIVE (n < 30)"
        else:
            v = "BETTER risk-adjusted" if r[0] > 0 and not m[2] < 0 else "not better"
        verdicts[c] = v
        st = s[f"net_{c}"].mean() if len(s) and f"net_{c}" in s else np.nan
        L.append(f"| {NAME[c]} | {H20.ci(x)} | {sd:,.0f} | {x.mean() / sd if sd else np.nan:+.3f} | "
                 f"{100 * (x > 0).mean():.0f} | {H20.max_dd(x):,.0f} | {x.min():+,.0f} | "
                 f"{-t[f'prem_{c}'].mean():+,.0f} | "
                 + ("-" if c == "B1" else f"{d.mean():+,.0f} ({m[0]:+,.0f}..{m[2]:+,.0f})") + " | "
                 + ("-" if c == "B1" else f"{x.mean() / sd - b1.mean() / b1.std(ddof=1):+.3f} ({r[0]:+.3f}..{r[2]:+.3f})")
                 + " | " + ("-" if c == "B1" else f"{np.mean(h1) if len(h1) else np.nan:+,.0f} / "
                                                   f"{np.mean(h2) if len(h2) else np.nan:+,.0f}")
                 + f" | {st:+,.0f} | {v} |")
    return L + [""]


def report(sets: dict, stress: dict, gate: str) -> str:
    L = ["# H025 - vertical DEBIT spreads vs naked option buying (SEMI-SYNTHETIC prices; pre-registered)", "",
         "NIFTY, 1 lot, nearest expiry, H020 engine (entry, index stop on 1-min close, 15:15 exit, net loss cap "
         f"Rs {H20.CAP:,.0f}), 0.5% spread each side, full charges per leg. Pricer gate: {gate}. IV constant in the day. "
         "'Better' (pre-registered) = mean/std difference CI > 0 AND the Rs difference CI not entirely < 0. "
         "Stress = spread x2, charges x1.5.", ""]
    for k, (t, title) in sets.items():
        L += block(t, stress.get(k, pd.DataFrame()), title)
    return "\n".join(L)


def main():
    sets, stress = {}, {}
    for key, kw, title in (("live", dict(scope="live"), "LIVE H014 signals (expiry / pre-expiry days)"),
                           ("all", dict(scope="all"), "ALL-DAYS trend signals"),
                           ("ctrl", dict(scope="all", control=True), "CONTROL: coin-flip direction every day")):
        sets[key] = (H20.run(structs=STRUCTS, **kw), title)
        stress[key] = H20.run(structs=STRUCTS, spread=2 * T.SPREAD, cost_mult=1.5, **kw)
        print(key, len(sets[key][0]), flush=True)
    sets["orb"] = (orb_set(), "ORB-30 signals (H024), index stop = opposite side of the range")
    stress["orb"] = orb_set(spread=2 * T.SPREAD, cost_mult=1.5)
    print("orb", len(sets["orb"][0]), flush=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    pd.concat([t.assign(set=k) for k, (t, _) in sets.items()]).to_csv(RESULTS / "H025_trades.csv.gz", index=False)
    (RESULTS / "H025.md").write_text(report(sets, stress, T.gate_index()))
    print((RESULTS / "H025.md").read_text())


if __name__ == "__main__":
    main()
