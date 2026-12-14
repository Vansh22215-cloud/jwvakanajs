"""H024 - momentum / breakout option BUYING (pre-registration: results/atlas_v2/H021_H025_prereg.md).
(a) ORB, intraday, SEMI-SYNTHETIC: Black-Scholes on the real 1-min index with the bhavcopy IV per strike (H014 pricer).
(b) BTST, REAL exchange EOD prices (bhavcopy close -> next open / close).
  python -m algo.atlas.research.h024 -> results/atlas_v2/H024.md / H024_orb.csv.gz / H024_btst.csv.gz"""
from __future__ import annotations

from datetime import time, timedelta

import numpy as np
import pandas as pd

from .. import costs as C
from ..config import RESULTS
from . import trend_options as T
from .h022 import day_paths
from .stockopt_vs_cash import lot_of

RANGES = (15, 30, 60)
STOPS, TARGETS = (0.3, 0.4), (0.6, None)
LAST_SIG = time(14, 0)          # breakout bar must CLOSE by 14:00
EXIT = time(15, 15)
SPREAD = 0.005
SPLIT = 2023
PRIMARY = dict(rng=30, filt="F4", stop=0.3, tgt=0.6)
BT_TARGETS, BT_MULT, BT_PRIMARY = (100, 50, 150), 1.5, dict(target=100, exit="open")


# ---------------- (a) ORB ----------------
def orb_signal(b5: pd.DataFrame, minutes: int):
    """Opening range = 5-min bars starting before 09:15 + minutes. First later 5-min bar whose CLOSE is beyond the
    range and which closes by 14:00 gives the side; entry is the next minute (the bar's close time)."""
    if b5.empty:
        return None
    d = b5.index[0].normalize()
    r_end = d + pd.Timedelta(hours=9, minutes=15 + minutes)
    rg = b5[b5.index < r_end]
    if len(rg) < minutes // 5:
        return None
    hi, lo = float(rg["high"].max()), float(rg["low"].min())
    after = b5[(b5.index >= r_end) & ((b5.index + pd.Timedelta(minutes=5)).time <= LAST_SIG)]
    for t, b in after.iterrows():
        side = 1 if b.close > hi else -1 if b.close < lo else 0
        if side:
            return dict(side=side, t_entry=t + pd.Timedelta(minutes=5), c=float(b.close), hi=hi, lo=lo,
                        width=(hi - lo) / float(rg["open"].iloc[0]))
    return None


def buy_sim(path: dict, adv_key: str, fav_key: str, lot, exch, stop, tgt, sp=SPREAD, cm=1.0) -> dict:
    """Long one option. path: o / h / l / c arrays of option MIDS per minute (h / l = value at the index high / low).
    Stop at entry mid x (1 - stop), target at x (1 + tgt), both checked from the entry minute (stop first when both
    are inside one minute); gap through a level -> that minute's open. Else exit at the last minute's close."""
    o, c, adv, fav = path["o"], path["c"], path[adv_key], path[fav_key]
    m0 = o[0]
    lo_l, hi_l = m0 * (1 - stop), (m0 * (1 + tgt) if tgt else np.inf)
    x, why = c[-1], "time"
    for j in range(len(c)):
        if adv[j] <= lo_l:
            x, why = (min(lo_l, o[j]) if j else lo_l), "stop"
            break
        if fav[j] >= hi_l:
            x, why = (max(hi_l, o[j]) if j else hi_l), "target"
            break
    e, xf = m0 * (1 + sp), x * (1 - sp)
    ch = C.charges("options", e * lot, xf * lot, 2, exch) * cm
    g = (xf - e) * lot
    return dict(net=g - ch, gross=g, mid_gross=(x - m0) * lot, premium=e * lot, why=why)


def orb_run(ix="NIFTY", data=None, months=None) -> pd.DataFrame:
    from .h018 import Pricers
    m1, m5 = data if data else T.load_index(ix)
    m1, m5 = m1[m1.index >= T.START[ix]], m5[m5.index >= T.START[ix]]
    days = sorted(set(m5.index.date))
    g5 = {d: g for d, g in m5.groupby(m5.index.date)}
    closes = m1["close"].groupby(m1.index.date).last()
    Pz = Pricers(ix, m1, days, months)
    widths = {R: [] for R in RANGES}
    rows = []
    for i, day in enumerate(days):
        b5 = g5[day]
        sigs = {R: orb_signal(b5, R) for R in RANGES}
        hist = {R: list(widths[R][-20:]) for R in RANGES}
        for R in RANGES:                                     # today's width enters the median only from tomorrow
            rg = b5[b5.index < b5.index[0].normalize() + pd.Timedelta(hours=9, minutes=15 + R)]
            if len(rg):
                widths[R].append((rg["high"].max() - rg["low"].min()) / rg["open"].iloc[0])
        if not any(sigs.values()) or i < 20:
            continue
        got = Pz.get(day)
        if got is None:
            continue
        pr, exps, d1 = got
        ma20 = float(closes[[d for d in days[i - 20:i]]].mean())
        for R, s in sigs.items():
            if not s or len(hist[R]) < 10:
                continue
            seen = d1[d1.index <= s["t_entry"]]
            if seen.empty or s["t_entry"].time() >= EXIT:
                continue
            vwap = float(((seen["high"] + seen["low"] + seen["close"]) / 3).mean())    # index: no volume, TP mean
            f1 = s["width"] < np.median(hist[R])
            f2 = s["side"] * (s["c"] - vwap) > 0
            f3 = s["side"] * (s["c"] - ma20) > 0
            atm = round(s["c"] / T.STEP[ix]) * T.STEP[ix]
            row = pr.contract(exps[0], atm, "CE")
            if row is None:
                continue
            lot, _ = lot_of(row._asdict())
            if not np.isfinite(lot):
                continue
            legs = [(atm, "CE", 1), (atm, "PE", 1)]
            paths, _ = day_paths(pr, exps[0], legs, d1, s["t_entry"].time(), EXIT)
            if paths is None:
                continue
            base = dict(ix=ix, day=str(day), year=day.year, rng=R, side=s["side"], t_entry=str(s["t_entry"]),
                        width=s["width"], F1=f1, F2=f2, F3=f3, F4=f1 and f2 and f3, lot=lot,
                        dte=(pd.Timestamp(exps[0]) - pd.Timestamp(day)).days)
            for flip in (False, True):
                sd = -s["side"] if flip else s["side"]
                ty = "CE" if sd > 0 else "PE"
                p = paths[(atm, ty)]
                adv, fav = ("l", "h") if ty == "CE" else ("h", "l")
                for st in STOPS:
                    for tg in TARGETS:
                        a = buy_sim(p, adv, fav, lot, T.EXCH[ix], st, tg)
                        z = buy_sim(p, adv, fav, lot, T.EXCH[ix], st, tg, sp=2 * SPREAD, cm=1.5)
                        rows.append(dict(base, flip=flip, stop=st, tgt=tg if tg else 0.0, net_stress=z["net"], **a))
    return pd.DataFrame(rows)


# ---------------- (b) BTST on real EOD ----------------
def bt_slip(p, m=1.0):
    return max(0.5, 0.01 * p) * m


def btst_chain(month_fn=None, ix="NIFTY") -> pd.DataFrame:
    from .h018 import month_nocache
    from .h021 import months
    month_fn = month_fn or month_nocache
    keep = []
    for ym in months():
        m = month_fn(ym)
        if m is None or not len(m):
            continue
        m = m[(m["symbol"] == ix) & m["type"].isin(["CE", "PE"])]
        if "exch" in m:
            m = m[m["exch"] == T.EXCH[ix]]
        dte = (pd.to_datetime(m["expiry"]) - pd.to_datetime(m["day"])).dt.days
        m = m[(dte >= 0) & (dte <= 20)]
        cols = [c for c in ("day", "expiry", "strike", "type", "open", "close", "contracts", "value", "lot", "qty")
                if c in m]
        keep.append(m[cols].copy())
    return pd.concat(keep, ignore_index=True) if keep else pd.DataFrame()


def _traded(r) -> bool:
    c = r.get("contracts")
    q = r.get("qty")
    return bool((pd.notna(c) and c > 0) or (pd.notna(q) and q > 0))


def btst_run(ch: pd.DataFrame, ix="NIFTY") -> pd.DataFrame:
    days = sorted(ch["day"].unique())
    by = {d: g for d, g in ch.groupby("day")}
    rows = []
    for i in range(1, len(days) - 1):
        p, d, n = days[i - 1], days[i], days[i + 1]
        g = by[d]
        exps = sorted(e for e in g["expiry"].unique() if e >= d)
        exps = [e for e in exps if e > n]                     # >= 2 trading days left: tomorrow is not the expiry
        if not exps:
            continue
        e = exps[0]
        today = g[g["expiry"] == e].set_index(["strike", "type"])
        prev = by[p][by[p]["expiry"] == e].set_index(["strike", "type"])
        nxt = by[n][by[n]["expiry"] == e].set_index(["strike", "type"])
        for ty in ("CE", "PE"):
            pv = prev[(prev.index.get_level_values(1) == ty) & (prev["close"] > 0)]
            pv = pv[[_traded(r) for r in pv.to_dict("records")]]
            for tgt in BT_TARGETS:
                if pv.empty:
                    continue
                key = (pv["close"] - tgt).abs().idxmin()
                pc = float(pv.loc[key, "close"])
                if key not in today.index:
                    continue
                tr = today.loc[key]
                if not _traded(tr) or not tr["close"] > 0:
                    continue
                tc = float(tr["close"])
                if tc < BT_MULT * pc:
                    continue
                lot, est = lot_of(dict(tr, strike=key[0]))
                base = dict(ix=ix, day=d, year=int(d[:4]), expiry=e, strike=key[0], type=ty, target=tgt,
                            prev_close=pc, close=tc, jump=tc / pc, lot=lot, lot_est=est)
                if not np.isfinite(lot):
                    rows.append(dict(base, skip="no lot"))
                    continue
                if key not in nxt.index or not _traded(nxt.loc[key]):
                    rows.append(dict(base, skip="not traded next day"))
                    continue
                nx = nxt.loc[key]
                for ex in ("open", "close"):
                    px = float(nx[ex]) if ex in nx and pd.notna(nx[ex]) else 0.0
                    if px <= 0:
                        rows.append(dict(base, exit=ex, skip=f"no next {ex}"))
                        continue
                    out = dict(base, exit=ex, exit_px=px, mid_gross=(px - tc) * lot)
                    for tag, m, cm in (("", 1.0, 1.0), ("_stress", 2.0, 1.5)):
                        E, X = tc + bt_slip(tc, m), max(px - bt_slip(px, m), 0.05)
                        chg = C.charges("options", E * lot, X * lot, 2, T.EXCH[ix]) * cm
                        out[f"net{tag}"] = (X - E) * lot - chg
                        if not tag:
                            out.update(gross=(X - E) * lot, premium=E * lot)
                    rows.append(out)
    return pd.DataFrame(rows)


# ---------------- report ----------------
def boot(x, n=5000, seed=24):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 2:
        return (np.nan,) * 3
    m = x[np.random.default_rng(seed).integers(0, len(x), (n, len(x)))].mean(1)
    return tuple(np.percentile(m, [5, 50, 95]))


def max_dd(x):
    eq = np.cumsum(np.asarray(x, float))
    return float(np.max(np.maximum.accumulate(np.r_[0, eq])[1:] - eq)) if len(eq) else 0.0


def ci(x):
    x = np.asarray(x, float)
    b = boot(x)
    return f"{np.mean(x):+,.0f} ({b[0]:+,.0f}..{b[2]:+,.0f})" if len(x) > 1 else "-"


def stats(g) -> dict:
    x = g["net"].to_numpy(float)
    h1, h2 = x[(g.year < SPLIT).to_numpy()], x[(g.year >= SPLIT).to_numpy()]
    b = boot(x)
    drag = (g["mid_gross"].mean() - g["net"].mean())
    return dict(n=len(x), mean=x.mean() if len(x) else np.nan, lo=b[0], hi=b[2], h1=h1.mean() if len(h1) else np.nan,
                h2=h2.mean() if len(h2) else np.nan, stress=g["net_stress"].mean() if len(g) else np.nan,
                drag=drag, drag_pct=100 * drag / g["premium"].mean() if len(g) else np.nan,
                win=100 * (x > 0).mean() if len(x) else np.nan, dd=max_dd(x), worst=x.min() if len(x) else np.nan,
                prem=g["premium"].mean() if len(g) else np.nan)


def row_md(lab, s) -> str:
    if not s["n"]:
        return f"| {lab} | 0 | - | | | | | | | |"
    return (f"| {lab} | {s['n']} | {s['mean']:+,.0f} ({s['lo']:+,.0f}..{s['hi']:+,.0f}) | {s['win']:.0f}% | "
            f"{s['dd']:,.0f} | {s['worst']:+,.0f} | {s['h1']:+,.0f} / {s['h2']:+,.0f} | {s['stress']:+,.0f} | "
            f"{s['drag']:,.0f} ({s['drag_pct']:.1f}% of premium) | {s['prem']:,.0f} |")


HDR = ["| Variant | n | Rs/trade (5..95% CI) | win | max DD | worst | 2019-22 / 2023-26 | stress | cost drag Rs | "
       "avg premium |", "|---|---|---|---|---|---|---|---|---|---|"]


def verdict(s, extra_ok=True) -> str:
    if s["n"] < 30:
        return f"INCONCLUSIVE (n = {s['n']} < 30)"
    ok = s["lo"] > 0 and s["h1"] > 0 and s["h2"] > 0 and s["stress"] > 0 and extra_ok
    return "PASS (forward-paper candidate only)" if ok else "FAIL -> KILL"


def orb_report(t: pd.DataFrame) -> list[str]:
    L = ["## (a) ORB option buying - SEMI-SYNTHETIC (BS on real 1-min index, bhavcopy IV, constant in the day)", ""]
    if t.empty:
        return L + ["No trades.", ""]
    for ix, ti in t.groupby("ix"):
        own, flp = ti[~ti.flip], ti[ti.flip]
        P = PRIMARY
        sel = lambda g, r=P["rng"], f=P["filt"], st=P["stop"], tg=P["tgt"]: g[(g.rng == r) & g[f] & (g.stop == st) &
                                                                                 (g.tgt == tg)]
        prim, ctl = sel(own), sel(flp)
        m = prim[["day", "net"]].merge(ctl[["day", "net"]], on="day", suffixes=("", "_flip"))
        d = (m["net"] - m["net_flip"]).to_numpy(float)
        bd = boot(d)
        s = stats(prim)
        L += [f"### {ix}", "", *HDR,
              row_md(f"**PRIMARY ORB-30, F4, -30% / +60%**", s),
              row_md("same days, direction FLIPPED (control)", stats(ctl)),
              row_md("primary, NON-expiry days only (pricer validated same-day)", stats(prim[prim.dte > 0])),
              row_md("primary, expiry days only (" + ("previous-day IV: buyers favoured" if T.ANCHOR == "legacy" else "open-print IV") + ")", stats(prim[prim.dte == 0]))]
        for f in ("F0", "F1", "F2", "F3"):
            g = own[(own.rng == 30) & (own.stop == 0.3) & (own.tgt == 0.6)]
            g = g if f == "F0" else g[g[f]]
            L.append(row_md(f"ORB-30 {f}, -30% / +60%", stats(g)))
        L += ["", f"Primary minus flipped control (paired, n = {len(d)}): "
              f"{np.mean(d) if len(d) else np.nan:+,.0f} ({bd[0]:+,.0f}..{bd[2]:+,.0f}).",
              f"**Verdict {ix}: {verdict(s, len(d) > 1 and bd[0] > 0)}**", "",
              "Sensitivity grid (share of variants with mean > 0, and their means):", "",
              "| Range | Filter | stop / target | n | Rs/trade (CI) | flipped Rs/trade |", "|---|---|---|---|---|---|"]
        pos = tot = 0
        for R in RANGES:
            for f in ("F0", "F4"):
                for st in STOPS:
                    for tg in (0.6, 0.0):
                        g = own[(own.rng == R) & (own.stop == st) & (own.tgt == tg)]
                        c = flp[(flp.rng == R) & (flp.stop == st) & (flp.tgt == tg)]
                        if f != "F0":
                            g, c = g[g[f]], c[c[f]]
                        if len(g) < 2:
                            continue
                        tot += 1
                        pos += g.net.mean() > 0
                        L.append(f"| ORB-{R} | {f} | -{st:.0%} / {'+' + format(tg, '.0%') if tg else 'none'} | "
                                 f"{len(g)} | {ci(g.net)} | {c.net.mean():+,.0f} |")
        L += ["", f"{pos} of {tot} variants have mean > 0.", ""]
        e = prim.copy()
        if len(e):
            L += [f"Primary exits: " + ", ".join(f"{k} {v}" for k, v in e.why.value_counts().items())
                  + f"; expiry-day share {100 * (e.dte == 0).mean():.0f}%.", ""]
    return L


def btst_report(b: pd.DataFrame) -> list[str]:
    L = ["## (b) BTST momentum buy - REAL exchange EOD prices (close -> next open)", "",
         "Contract chosen by its PREVIOUS close (nearest the target premium); bought only if today's close >= 1.5 x "
         "that; slippage max(Rs 0.5, 1%) per fill, full charges. Bhavcopy closes/opens are prints, not quotes.", ""]
    if b.empty:
        return L + ["No trades.", ""]
    ok = b[b.get("skip").isna()] if "skip" in b else b
    sk = b[b["skip"].notna()] if "skip" in b else b.iloc[0:0]
    L += HDR
    prim = ok[(ok.target == BT_PRIMARY["target"]) & (ok.exit == BT_PRIMARY["exit"])]
    s = stats(prim)
    L.append(row_md("**PRIMARY Rs 100, 1.5x, next OPEN (CE + PE)**", s))
    for ty in ("CE", "PE"):
        L.append(row_md(f"Rs 100 next open, {ty} only", stats(prim[prim.type == ty])))
    for tg in BT_TARGETS:
        for ex in ("open", "close"):
            if (tg, ex) == (100, "open"):
                continue
            L.append(row_md(f"Rs {tg}, next {ex}", stats(ok[(ok.target == tg) & (ok.exit == ex)])))
    L += ["", f"Signals skipped (no next-day trade / no lot / no open): {len(sk)}.",
          f"**Verdict BTST: {verdict(s)}**", ""]
    return L


def report(t: pd.DataFrame, b: pd.DataFrame, gate: str) -> str:
    L = ["# H024 - momentum / breakout option buying (pre-registered 13 Dec 2026)", "",
         f"1 lot, 0.5% spread each side (ORB), full Indian charges per leg. Pricer gate: {gate}.", ""]
    return "\n".join(L + orb_report(t) + btst_report(b))


def main():
    out = []
    for ix in ("NIFTY", "BANKNIFTY", "SENSEX"):
        try:
            t = orb_run(ix)
        except FileNotFoundError:
            continue
        print(ix, len(t), flush=True)
        out.append(t)
    t = pd.concat(out, ignore_index=True) if out else pd.DataFrame()
    b = btst_run(btst_chain())
    RESULTS.mkdir(parents=True, exist_ok=True)
    t.to_csv(RESULTS / "H024_orb.csv.gz", index=False)
    b.to_csv(RESULTS / "H024_btst.csv.gz", index=False)
    (RESULTS / "H024.md").write_text(report(t, b, T.gate_index()))
    print((RESULTS / "H024.md").read_text())


if __name__ == "__main__":
    main()
