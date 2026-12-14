"""Market snapshot for Claude's own paper trader, written by every live stock scan (no extra API calls: it reuses the
5-min candles the scan already downloaded).  -> results/market/<day>_<HHMM>.csv  (+ results/market/latest.csv)
One row per F&O stock plus NIFTY: last price, change vs previous close and today's open, day high/low, VWAP,
last 15/30/60-min change, relative volume vs the 10-day average at the same time of day, 14-day daily ATR %,
previous day high/low, 5-min RSI(14), and whether the stock is in today's F&O ban."""
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent.parent / "results" / "market"


def _rsi(c, n=14):
    d = np.diff(c)
    if len(d) < n:
        return np.nan
    up, dn = np.clip(d, 0, None), np.clip(-d, 0, None)
    au, ad = up[:n].mean(), dn[:n].mean()
    for u, w in zip(up[n:], dn[n:]):
        au, ad = (au * (n - 1) + u) / n, (ad * (n - 1) + w) / n
    return 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)


def row(sym, df, today):
    df = df.sort_index()
    df = df[pd.Index(df.index).date <= today]             # audit B16: nothing after `today` (rsi5m read df[-60:])
    d = pd.Index(df.index).date
    t = df[d == today]
    past = df[d < today]
    if t.empty or past.empty:
        return None
    pdays = pd.Index(past.index).date
    last_day = pdays.max()
    prev = past[pdays == last_day]
    pc = float(prev.close.iloc[-1])
    last = float(t.close.iloc[-1])
    n = len(t)
    tp = (t.high + t.low + t.close) / 3
    vwap = float((tp * t.volume).sum() / t.volume.sum()) if t.volume.sum() > 0 else np.nan
    # relative volume: today's volume so far vs the average of the previous 10 days over the same number of candles
    vols = [g.volume.iloc[:n].sum() for _, g in past.groupby(pdays) if len(g) >= n][-10:]
    rvol = float(t.volume.sum() / np.mean(vols)) if vols and np.mean(vols) > 0 else np.nan
    daily = past.groupby(pdays).agg(h=("high", "max"), l=("low", "min"), c=("close", "last"))
    tr = np.maximum(daily.h - daily.l, np.maximum(abs(daily.h - daily.c.shift()), abs(daily.l - daily.c.shift())))
    atr = float(tr.tail(14).mean() / pc * 100) if len(tr) > 1 else np.nan
    ch = lambda k: float(last / t.close.iloc[-1 - k] * 100 - 100) if n > k else np.nan
    return dict(sym=sym, time=str(t.index[-1])[11:16], last=round(last, 2), chg_pct=round(last / pc * 100 - 100, 2),
                from_open_pct=round(last / float(t.open.iloc[0]) * 100 - 100, 2),
                day_high=round(float(t.high.max()), 2), day_low=round(float(t.low.min()), 2),
                vwap=round(vwap, 2), vs_vwap_pct=round(last / vwap * 100 - 100, 2) if vwap == vwap else np.nan,
                chg_15m=round(ch(3), 2), chg_30m=round(ch(6), 2), chg_60m=round(ch(12), 2),
                rvol=round(rvol, 2), atr14_pct=round(atr, 2),
                pdh=round(float(prev.high.max()), 2), pdl=round(float(prev.low.min()), 2),
                rsi5m=round(_rsi(df.close.to_numpy()[-60:]), 1))


def write(frames, nifty, t_now, banned=()):
    today = t_now.date()
    rows = []
    n = nifty.drop(columns=["day"], errors="ignore")
    r = row("NIFTY", n, today)
    if r:
        rows.append(r)
    for sym, df in frames.items():
        try:
            r = row(sym, df, today)
        except Exception:
            r = None
        if r:
            r["fno_ban"] = sym in banned
            rows.append(r)
    if not rows:
        return None
    S = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / f"{today}_{t_now:%H%M}.csv"
    S.to_csv(f, index=False)
    S.to_csv(OUT / "latest.csv", index=False)
    return f
