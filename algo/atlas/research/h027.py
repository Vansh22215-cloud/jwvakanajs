"""H027 - EMA 60 / 260 alignment on 1-day, 4-hour and 1-hour; enter on alignment, exit on the 1-hour flip.
Pre-registration (fixed before any result): results/atlas_v2/H027_prereg.md. Index FUTURE, 1 lot, real index bars.
  python -m algo.atlas.research.h027 -> results/atlas_v2/H027.md, H027_trades.csv.gz"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ...research import DATA
from .. import costs as C
from ..config import RESULTS
from . import trend_options as T

FAST, SLOW = 60, 260
LOT = {"NIFTY": 65, "BANKNIFTY": 30, "SENSEX": 20}
SLIP = 0.0001                 # per side (config/atlas/charges.yaml futures slippage)
SPLIT = 2023
SEED = 27
DAY_END = pd.Timedelta(hours=15, minutes=30)


# ---------------- bars + signals (pure, no look-ahead) ----------------
def bars(m1: pd.DataFrame, minutes: int) -> pd.DataFrame:
    """Kite-style intraday bars from 09:15; 'end' = bar close time, capped at 15:30."""
    b = m1.resample(f"{minutes}min", origin="start_day", offset="9h15min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    end = b.index + pd.Timedelta(minutes=minutes)
    cap = b.index.normalize() + DAY_END
    b["end"] = np.minimum(end.values, cap.values)
    return b


def daily(m1: pd.DataFrame, day_file: pd.DataFrame | None = None) -> pd.DataFrame:
    d = m1.groupby(m1.index.date).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                                      close=("close", "last"))
    d.index = pd.to_datetime(d.index)
    if day_file is not None and len(day_file):
        x = day_file[["open", "high", "low", "close"]].copy()
        x.index = pd.to_datetime(pd.DatetimeIndex(x.index).date)
        d = pd.concat([x[x.index < d.index.min()], d])
    return d


def ema_sig(close: pd.Series, mode: str = "cross") -> pd.Series:
    """+1 BUY / -1 SELL / 0 none / NaN before SLOW bars exist. cross: EMA60 vs EMA260; stacked: close>EMA60>EMA260."""
    f = close.ewm(span=FAST, adjust=False).mean()
    s = close.ewm(span=SLOW, adjust=False).mean()
    if mode == "cross":
        sig = np.sign(f - s)
    else:
        sig = pd.Series(np.where((close > f) & (f > s), 1, np.where((close < f) & (f < s), -1, 0)), index=close.index)
    sig = sig.astype(float)
    sig.iloc[:SLOW - 1] = np.nan
    return sig


def frame(m1: pd.DataFrame, day_file=None, mode="cross") -> pd.DataFrame:
    """One row per 1-hour bar: open/close/time + the three signals as known at that bar's CLOSE."""
    h1, h4, d = bars(m1, 60), bars(m1, 240), daily(m1, day_file)
    f = pd.DataFrame({"open": h1.open, "close": h1.close, "end": h1.end})
    f["s1"] = ema_sig(h1.close, mode).values
    f["ema60_1h"] = h1.close.ewm(span=FAST, adjust=False).mean().values
    s4 = ema_sig(h4.close, mode)
    k = np.searchsorted(h4.end.values, f.end.values, side="right") - 1          # last COMPLETED 4h bar
    f["s4"] = np.where(k >= 0, s4.values[np.clip(k, 0, None)], np.nan)
    sd = ema_sig(d.close, mode).shift(1)                                         # previous session's signal
    f["sd"] = sd.reindex(pd.to_datetime(f.index.date)).values
    return f


# ---------------- trades ----------------
def walk(f: pd.DataFrame, mode="cross") -> list[dict]:
    o, c, s1, s4, sd = (f[k].to_numpy(float) for k in ("open", "close", "s1", "s4", "sd"))
    e60 = f["ema60_1h"].to_numpy(float)
    idx = f.index
    out, pos, j0 = [], 0, None
    for i in range(len(f) - 1):
        al = s1[i] if (s1[i] == s4[i] == sd[i] and s1[i] in (1.0, -1.0)) else 0
        if pos:
            flip = (s1[i] == -pos) if mode == "cross" else ((c[i] < e60[i]) if pos > 0 else (c[i] > e60[i]))
            if flip:
                out.append(dict(side=pos, t_in=idx[j0], t_out=idx[i + 1], e=o[j0], x=o[i + 1], bars=i + 1 - j0,
                                why="1h flip"))
                pos = 0
                if al == -out[-1]["side"]:
                    pos, j0 = int(al), i + 1
                continue
        elif al:
            pos, j0 = int(al), i + 1
    if pos:
        out.append(dict(side=pos, t_in=idx[j0], t_out=idx[-1], e=o[j0], x=c[-1], bars=len(f) - 1 - j0, why="end"))
    return out


def pnl(ix, side, e, x, t_in, t_out, slip=SLIP, cm=1.0) -> dict:
    lot, exch = LOT[ix], T.EXCH[ix]
    ep, xp = e * (1 + side * slip), x * (1 - side * slip)
    gross = side * (xp - ep) * lot
    buy, sell = (ep * lot, xp * lot) if side > 0 else (xp * lot, ep * lot)
    ch = C.charges("futures", buy, sell, 2, exch) * cm
    rolls = (t_out.year * 12 + t_out.month) - (t_in.year * 12 + t_in.month)
    roll = rolls * (C.charges("futures", x * lot, x * lot, 2, exch) * cm + 2 * slip * x * lot)
    return dict(net=gross - ch - roll, mid_gross=side * (x - e) * lot, charges=ch + roll, rolls=rolls)


def run(ix="NIFTY", data=None, day_file=None) -> pd.DataFrame:
    if data is None:
        m1, _ = T.load_index(ix)
        try:
            day_file = pd.read_parquet(DATA / f"{ix}_day.parquet")
        except (OSError, ValueError):
            day_file = None
    else:
        m1 = data
    rng = np.random.default_rng(SEED)
    rows = []
    for mode in ("cross", "stacked"):
        f = frame(m1, day_file, mode)
        o, years, pos_of = f["open"].to_numpy(float), f.index.year, {t: i for i, t in enumerate(f.index)}
        by_year = {y: np.flatnonzero(years == y) for y in np.unique(years)}
        for t in walk(f, mode):
            a = pnl(ix, t["side"], t["e"], t["x"], t["t_in"], t["t_out"])
            z = pnl(ix, t["side"], t["e"], t["x"], t["t_in"], t["t_out"], slip=5 * SLIP, cm=1.5)
            ctl = np.nan
            cand = by_year[t["t_in"].year]
            cand = cand[cand + t["bars"] < len(f)]
            if mode == "cross" and len(cand) and t["why"] != "end":
                r = int(cand[rng.integers(len(cand))])
                ctl = pnl(ix, t["side"], o[r], o[r + t["bars"]], f.index[r], f.index[r + t["bars"]])["net"]
            rows.append(dict(ix=ix, mode=mode, side=t["side"], t_in=str(t["t_in"]), t_out=str(t["t_out"]),
                             year=t["t_in"].year, e=t["e"], x=t["x"], hold_h=t["bars"], why=t["why"],
                             net_stress=z["net"], ctl=ctl, i_in=pos_of[t["t_in"]], **a))
    t = pd.DataFrame(rows)
    if len(t):
        f = frame(m1, day_file, "cross")
        first = f.dropna(subset=["s1", "s4", "sd"]).index.min()
        g = f[f.index >= first]
        bh = pnl(ix, 1, float(g.open.iloc[0]), float(g.close.iloc[-1]), g.index[0], g.index[-1])
        t.attrs["buyhold"] = dict(net=bh["net"], start=str(g.index[0]), end=str(g.index[-1]))
    return t


# ---------------- report ----------------
def boot(x, n=5000, seed=SEED):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 2:
        return (np.nan,) * 3
    m = x[np.random.default_rng(seed).integers(0, len(x), (n, len(x)))].mean(1)
    return tuple(np.percentile(m, [5, 50, 95]))


def stats(g: pd.DataFrame) -> dict:
    x = g["net"].to_numpy(float)
    if not len(x):
        return dict(n=0)
    eq = np.cumsum(x)
    b = boot(x)
    h1, h2 = x[(g.year < SPLIT).to_numpy()], x[(g.year >= SPLIT).to_numpy()]
    yrs = max(1, g.year.nunique())
    return dict(n=len(x), mean=x.mean(), lo=b[0], hi=b[2], win=100 * (x > 0).mean(),
                dd=float(np.max(np.maximum.accumulate(np.r_[0, eq])[1:] - eq)), worst=x.min(), total=x.sum(),
                h1=h1.mean() if len(h1) else np.nan, h2=h2.mean() if len(h2) else np.nan,
                stress=g["net_stress"].mean(), drag=(g["mid_gross"] - g["net"]).mean(), hold=g.hold_h.mean(),
                per_year=len(x) / yrs)


HDR = ["| Variant | n | Rs/trade (5..95% CI) | win | total | max DD | worst | before / from 2023 | stress | "
       "cost drag | avg hold (1h bars) | trades/yr |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]


def row(lab, s) -> str:
    if not s.get("n"):
        return f"| {lab} | 0 | - | | | | | | | | | |"
    return (f"| {lab} | {s['n']} | {s['mean']:+,.0f} ({s['lo']:+,.0f}..{s['hi']:+,.0f}) | {s['win']:.0f}% | "
            f"{s['total']:+,.0f} | {s['dd']:,.0f} | {s['worst']:+,.0f} | {s['h1']:+,.0f} / {s['h2']:+,.0f} | "
            f"{s['stress']:+,.0f} | {s['drag']:,.0f} | {s['hold']:.0f} | {s['per_year']:.1f} |")


def verdict(s, paired_lo) -> str:
    if s.get("n", 0) < 30:
        return f"INCONCLUSIVE (n = {s.get('n', 0)} < 30)"
    ok = s["lo"] > 0 and s["h1"] > 0 and s["h2"] > 0 and s["stress"] > 0 and paired_lo > 0
    return "PASS (forward-paper candidate only)" if ok else "FAIL -> KILL"


def report(parts: list[pd.DataFrame]) -> str:
    L = ["# H027 - EMA 60 / 260 alignment on 1-day, 4-hour, 1-hour (index future, 1 lot)", "",
         "Pre-registered 14 Dec 2026 (results/atlas_v2/H027_prereg.md). Entry when all three timeframes agree "
         "(EMA60 vs EMA260), exit when the 1-hour signal flips; next 1-hour bar's open; full futures charges, 0.01% "
         "slippage per side, a roll round trip per month-end held. Stress = slippage x5, charges x1.5.", ""]
    for t in parts:
        if t.empty:
            continue
        ix = t.ix.iloc[0]
        p, s2 = t[t["mode"] == "cross"], t[t["mode"] == "stacked"]
        sp = stats(p)
        ok = p.dropna(subset=["ctl"])
        dd = (ok["net"] - ok["ctl"]).to_numpy(float)
        bd = boot(dd)
        bh = t.attrs.get("buyhold", {})
        L += [f"## {ix} ({p.t_in.min()[:10] if len(p) else '-'} .. {p.t_out.max()[:10] if len(p) else '-'})", "", *HDR,
              row("**PRIMARY (EMA60 vs EMA260)**", sp),
              row("random-entry control (same side, year, hold)", stats(ok.assign(net=ok.ctl))),
              row("long only", stats(p[p.side > 0])), row("short only", stats(p[p.side < 0])),
              row("STACKED reading (secondary)", stats(s2)), "",
              f"Paired primary minus control (n = {len(dd)}): {np.mean(dd) if len(dd) else np.nan:+,.0f} "
              f"({bd[0]:+,.0f}..{bd[2]:+,.0f}).",
              f"Buy-and-hold 1 lot over the same span ({bh.get('start', '-')[:10]} .. {bh.get('end', '-')[:10]}): "
              f"{bh.get('net', np.nan):+,.0f} vs the rule's total {sp.get('total', np.nan):+,.0f}.", "",
              f"**Verdict {ix}: {verdict(sp, bd[0] if len(dd) > 1 else np.nan)}**", ""]
    return "\n".join(L)


def main():
    parts = []
    for ix in ("NIFTY", "BANKNIFTY", "SENSEX"):
        try:
            t = run(ix)
        except FileNotFoundError:
            continue
        print(ix, len(t), flush=True)
        parts.append(t)
    RESULTS.mkdir(parents=True, exist_ok=True)
    pd.concat(parts).to_csv(RESULTS / "H027_trades.csv.gz", index=False)
    md = report(parts)
    (RESULTS / "H027.md").write_text(md + "\n")
    print(md)


if __name__ == "__main__":
    main()
