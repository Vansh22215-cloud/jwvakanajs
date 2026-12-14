"""H026 - flipped 30-min level retest + 5-min candle trigger, ATM option BUYING.
Pre-registration (fixed before any result): results/atlas_v2/H026_prereg.md.
Semi-synthetic option prices exactly as H024 (BS on the real 1-min index, bhavcopy IV per strike).
  python -m algo.atlas.research.h026 -> results/atlas_v2/H026.md, H026_trades.csv.gz"""
from __future__ import annotations

from datetime import time

import numpy as np
import pandas as pd

from .. import costs as C
from ..config import RESULTS
from . import trend_options as T
from .h024 import HDR, SPREAD, boot, row_md, stats

K = 2                      # swing pivot: 2 bars each side
LOOKBACK = 10              # previous sessions of 30-min bars
ZONE, BUF = .05, .02       # x daily ATR
RISK = (.05, .6)           # allowed index risk, x daily ATR
WAIT = 15                  # minutes after the setup bar's close for the trigger
SETUP_FROM, SETUP_TO = time(9, 45), time(14, 30)     # setup bar CLOSE window
LAST_ENTRY, EXIT = time(14, 45), time(15, 15)
SEED = 26


# ---------------- levels (pure, no look-ahead) ----------------
def bars30(m5: pd.DataFrame) -> pd.DataFrame:
    b = m5.resample("30min", origin="start_day", offset="9h15min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    return b[(b.index.time >= time(9, 15)) & (b.index.time <= time(15, 15))]


def levels(b30: pd.DataFrame, zone: float) -> list[dict]:
    """Flipped 30-min swing levels. Each: level, kind (+1 support from a broken swing HIGH, -1 resistance from a broken
    swing LOW), known (Timestamp the swing was confirmed), on (flip time), off (cancel time or None) and the raw swing
    list for targets. Times are bar CLOSE times (start + 30 min); a level is usable at t only if on <= t < off."""
    h, l, c = (b30[k].to_numpy(float) for k in ("high", "low", "close"))
    end = b30.index + pd.Timedelta(minutes=30)
    n, out = len(h), []
    for i in range(K, n - K):
        for kind, arr, cmp in ((1, h, np.greater), (-1, l, np.less)):
            v = arr[i]
            if not (cmp(v, arr[i - K:i]).all() and cmp(v, arr[i + 1:i + K + 1]).all()):
                continue
            known = end[i + K]
            on = off = None
            for j in range(i + K + 1, n):
                if on is None and kind * (c[j] - v) > 0:
                    on = end[j]
                elif on is not None and kind * (c[j] - (v - kind * zone)) < 0:
                    off = end[j]
                    break
            out.append(dict(level=float(v), kind=kind, known=known, on=on, off=off, swing=end[i]))
    return out


def active(lv: list[dict], t, kind: int) -> list[float]:
    return [x["level"] for x in lv if x["kind"] == kind and x["on"] is not None and x["on"] <= t
            and (x["off"] is None or x["off"] > t)]


def target(lv: list[dict], t, side: int, entry: float, risk: float) -> float:
    """Nearest confirmed swing (high for CE, low for PE) between 1R and 4R beyond entry, else 2R."""
    cand = sorted(side * (x["level"] - entry) for x in lv
                  if x["kind"] == side and x["known"] <= t and risk <= side * (x["level"] - entry) <= 4 * risk)
    return entry + side * (cand[0] if cand else 2 * risk)


def find_trades(b5_day: pd.DataFrame, m1_day: pd.DataFrame, lv: list[dict], atr: float) -> list[dict]:
    """First trigger per side on one day. b5_day / m1_day: today's bars only. Uses only data known at each step."""
    z, out, done = ZONE * atr, [], set()
    for t0, b in b5_day.iterrows():
        tc = t0 + pd.Timedelta(minutes=5)                          # setup bar close
        if not (SETUP_FROM <= tc.time() <= SETUP_TO):
            continue
        for side in (1, -1):
            if side in done:
                continue
            red = b.close < b.open
            if (side > 0 and not red) or (side < 0 and (red or b.close == b.open)):
                continue
            hit = None
            for L in active(lv, t0, side):
                if side > 0 and b.open > L and b.low <= L + z and b.close >= L - z:
                    hit = L if hit is None else max(hit, L)
                if side < 0 and b.open < L and b.high >= L - z and b.close <= L + z:
                    hit = L if hit is None else min(hit, L)
            if hit is None:
                continue
            trig = b.high if side > 0 else b.low
            stop = (min(hit - z, b.low) - BUF * atr) if side > 0 else (max(hit + z, b.high) + BUF * atr)
            w = m1_day[(m1_day.index >= tc) & (m1_day.index < tc + pd.Timedelta(minutes=WAIT))]
            for tm, r in w.iterrows():
                if (side > 0 and r.low <= stop) or (side < 0 and r.high >= stop):
                    break                                           # stopped before the trigger: setup cancelled
                if (side > 0 and r.high > trig) or (side < 0 and r.low < trig):
                    te = tm + pd.Timedelta(minutes=1)
                    nxt = m1_day[m1_day.index >= te]
                    if te.time() > LAST_ENTRY or nxt.empty:
                        break
                    e = float(nxt["open"].iloc[0])
                    risk = side * (e - stop)
                    if not (RISK[0] * atr <= risk <= RISK[1] * atr):
                        break
                    out.append(dict(side=side, t_setup=t0, t_entry=nxt.index[0], level=hit, e_idx=e, stop=stop,
                                    tgt=target(lv, te, side, e, risk), risk=risk))
                    done.add(side)
                    break
    return out


def index_walk(m1_day: pd.DataFrame, t_entry, side: int, stop: float, tgt: float):
    """Index-level exit: (exit time, index level used for pricing, why). Stop first inside a minute; gap -> open."""
    m = m1_day[(m1_day.index >= t_entry) & (m1_day.index.time < EXIT)]
    for tm, r in m.iterrows():
        if side * (r.low if side > 0 else r.high) <= side * stop:
            return tm, (min(stop, r.open) if side > 0 else max(stop, r.open)), "stop"
        if side * (r.high if side > 0 else r.low) >= side * tgt:
            return tm, (max(tgt, r.open) if side > 0 else min(tgt, r.open)), "target"
    if m.empty:
        return None
    return m.index[-1], float(m["close"].iloc[-1]), "time"


# ---------------- option P&L ----------------
def opt_pnl(pr, exp, strike, ty, lot, exch, t_in, s_in, t_out, s_out, sp=SPREAD, cm=1.0):
    p0, p1 = pr.price(exp, strike, ty, s_in, t_in), pr.price(exp, strike, ty, s_out, t_out)
    if p0 is None or p1 is None:
        return None
    e, x = p0 * (1 + sp), p1 * (1 - sp)
    g = (x - e) * lot
    return dict(net=g - C.charges("options", e * lot, x * lot, 2, exch) * cm, gross=g, mid_gross=(p1 - p0) * lot,
                premium=e * lot)


def run(ix="NIFTY", data=None, months=None) -> pd.DataFrame:
    from .h018 import Pricers
    from .stockopt_vs_cash import lot_of
    m1, m5 = data if data else T.load_index(ix)
    d = m1.groupby(m1.index.date).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    pc = d.close.shift(1)
    atr = np.maximum(d.high - d.low, np.maximum((d.high - pc).abs(), (d.low - pc).abs())).rolling(14).mean().shift(1)
    m1, m5 = m1[m1.index >= T.START[ix]], m5[m5.index >= pd.Timestamp(T.START[ix]) - pd.Timedelta(days=21)]
    days = sorted(set(m1.index.date))
    g1 = {k: g for k, g in m1.groupby(m1.index.date)}
    b30 = bars30(m5)
    g30 = {k: g for k, g in b30.groupby(b30.index.date)}
    d30 = sorted(g30)
    g5 = {k: g for k, g in m5.groupby(m5.index.date)}
    Pz = Pricers(ix, m1, days, months)
    rng = np.random.default_rng(SEED)
    rows = []
    for day in days:
        A = atr.get(day, np.nan)
        if not np.isfinite(A) or day not in g5 or day not in g30:
            continue
        k = d30.index(day)
        if k < LOOKBACK:
            continue
        w30 = pd.concat([g30[x] for x in d30[k - LOOKBACK:k + 1]])
        lv = levels(w30, ZONE * A)
        trades = find_trades(g5[day], g1[day], lv, A)
        if not trades:
            continue
        got = Pz.get(day)
        if got is None:
            continue
        pr, exps, d1 = got
        am = d1[d1.index.time < time(10, 15)]
        f1 = bool(len(am) and (am["high"].max() - am["low"].min()) < .5 * A)
        cands = [t for t in g5[day].index + pd.Timedelta(minutes=5) if SETUP_FROM <= t.time() <= SETUP_TO]
        for t in trades:
            ty = "CE" if t["side"] > 0 else "PE"
            strike = round(t["e_idx"] / T.STEP[ix]) * T.STEP[ix]
            row = pr.contract(exps[0], strike, ty)
            if row is None:
                continue
            lot, _ = lot_of(row._asdict())
            if not np.isfinite(lot):
                continue
            ex = index_walk(d1, t["t_entry"], t["side"], t["stop"], t["tgt"])
            if ex is None:
                continue
            a = opt_pnl(pr, exps[0], strike, ty, lot, T.EXCH[ix], t["t_entry"], t["e_idx"], ex[0], ex[1])
            z = opt_pnl(pr, exps[0], strike, ty, lot, T.EXCH[ix], t["t_entry"], t["e_idx"], ex[0], ex[1],
                        sp=2 * SPREAD, cm=1.5)
            if a is None:
                continue
            # random-time control: same day/side, same stop & target distances (index points)
            ctl = np.nan
            tc = cands[rng.integers(len(cands))] if cands else None
            if tc is not None:
                cm1 = d1[d1.index >= tc]
                if len(cm1) and cm1.index[0].time() <= LAST_ENTRY:
                    ce = float(cm1["open"].iloc[0])
                    cs, ct = ce - t["side"] * t["risk"], ce + (t["tgt"] - t["e_idx"])
                    cx = index_walk(d1, cm1.index[0], t["side"], cs, ct)
                    ck = round(ce / T.STEP[ix]) * T.STEP[ix]
                    if cx is not None and pr.contract(exps[0], ck, ty) is not None:
                        cr = opt_pnl(pr, exps[0], ck, ty, lot, T.EXCH[ix], cm1.index[0], ce, cx[0], cx[1])
                        ctl = cr["net"] if cr else np.nan
            rows.append(dict(ix=ix, day=str(day), year=day.year, side=t["side"], type=ty, t_entry=str(t["t_entry"]),
                             level=t["level"], e_idx=t["e_idx"], stop=t["stop"], tgt=t["tgt"], risk_atr=t["risk"] / A,
                             idx_R=t["side"] * (ex[1] - t["e_idx"]) / t["risk"], why=ex[2], F1=f1, lot=lot,
                             dte=(pd.Timestamp(exps[0]) - pd.Timestamp(day)).days, net_stress=z["net"], ctl=ctl, **a))
    return pd.DataFrame(rows)


# ---------------- report ----------------
def report(t: pd.DataFrame) -> str:
    L = ["# H026 - flipped 30-min level retest + 5-min candle trigger, ATM option buying", "",
         "Pre-registered 14 Dec 2026 (results/atlas_v2/H026_prereg.md). Semi-synthetic option prices (H024 pricer), "
         "1 lot, 0.5% spread per side, full Indian charges; stress = 1% spread and charges x1.5.", ""]
    if t.empty:
        return "\n".join(L + ["No trades.", ""])
    for ix, g in t.groupby("ix"):
        split = 2023 if ix != "SENSEX" else 2025
        g = g.copy()
        s = stats(g.assign(year=np.where(g.year < split, 2019, 2023)))
        ok = g.dropna(subset=["ctl"])
        dd = (ok["net"] - ok["ctl"]).to_numpy(float)
        bd = boot(dd)
        L += [f"## {ix} ({g.day.min()} .. {g.day.max()})", "", *HDR,
              row_md("**PRIMARY (whole rule, F0)**", s),
              row_md("random-time control, same distances", stats(ok.assign(net=ok.ctl, year=np.where(
                  ok.year < split, 2019, 2023)))),
              row_md("CE (support retest) only", stats(g[g.side > 0].assign(year=np.where(g[g.side > 0].year < split,
                                                                                          2019, 2023)))),
              row_md("PE (resistance retest) only", stats(g[g.side < 0].assign(year=np.where(g[g.side < 0].year < split,
                                                                                             2019, 2023)))),
              row_md("F1 sideways morning (secondary)", stats(g[g.F1].assign(year=np.where(g[g.F1].year < split,
                                                                                         2019, 2023)))),
              row_md("non-expiry days", stats(g[g.dte > 0].assign(year=np.where(g[g.dte > 0].year < split, 2019, 2023)))),
              row_md("expiry days", stats(g[g.dte == 0].assign(year=np.where(g[g.dte == 0].year < split, 2019, 2023)))),
              "", f"Halves: before / from {split}. Index-only result before option frictions: mean {g.idx_R.mean():+.2f}R "
              f"(stop {100 * (g.why == 'stop').mean():.0f}%, target {100 * (g.why == 'target').mean():.0f}%, time "
              f"{100 * (g.why == 'time').mean():.0f}%).",
              f"Paired primary minus control (n = {len(dd)}): {np.mean(dd) if len(dd) else np.nan:+,.0f} "
              f"({bd[0]:+,.0f}..{bd[2]:+,.0f}).", ""]
        if s["n"] < 30:
            v = f"INCONCLUSIVE (n = {s['n']} < 30)"
        else:
            v = ("PASS (forward-paper candidate only)" if s["lo"] > 0 and s["h1"] > 0 and s["h2"] > 0 and
                 s["stress"] > 0 and len(dd) > 1 and bd[0] > 0 else "FAIL -> KILL")
        L += [f"**Verdict {ix}: {v}**", ""]
    return "\n".join(L)


def main():
    out = []
    for ix in ("NIFTY", "BANKNIFTY", "SENSEX"):
        try:
            t = run(ix)
        except FileNotFoundError:
            continue
        print(ix, len(t), flush=True)
        out.append(t)
    t = pd.concat(out) if out else pd.DataFrame()
    RESULTS.mkdir(parents=True, exist_ok=True)
    t.to_csv(RESULTS / "H026_trades.csv.gz", index=False)
    md = report(t)
    (RESULTS / "H026.md").write_text(md + "\n")
    print(md)


if __name__ == "__main__":
    main()
