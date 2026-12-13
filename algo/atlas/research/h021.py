"""H021 - regime-filtered defined-risk short premium (iron condor / credit spreads), positional, on REAL exchange
EOD prices (pre-registration: results/atlas_v2/H021_H025_prereg.md).
  python -m algo.atlas.research.h021 -> results/atlas_v2/H021.md / H021_trades.csv.gz"""
from __future__ import annotations

import math
from datetime import date

import numpy as np
import pandas as pd

from .. import costs as C
from ..config import RESULTS, load
from ..options import pricing as P
from . import regime as R
from .stockopt_vs_cash import lot_of

EXCH = {"NIFTY": "NSE", "BANKNIFTY": "NSE", "SENSEX": "BSE"}
STEP = {"NIFTY": 50, "BANKNIFTY": 100, "SENSEX": 100}
WMULT = {"NIFTY": 1, "BANKNIFTY": 2, "SENSEX": 3}
DELTAS, WINGS, STRUCTS = (0.15, 0.20, 0.25), (100, 200, 300), ("IC", "PCS", "CCS")
STOPS, EXITS = (2.0, 1.5), ("before_expiry", "hold_expiry")
TP = 0.5
SPLIT = 2023
PRIMARY = dict(struct="IC", delta=0.20, wing=200, stop=2.0, exit="before_expiry")


def slip(p, m=1.0):
    return max(0.5, 0.01 * p) * m


def months():
    return [f"{y}-{m:02d}" for y in range(2019, 2027) for m in range(1, 13)]


def load_chain(ix: str, spot: pd.Series, month_fn=None) -> dict:
    """{expiry: DataFrame(day, strike, type, close, settle, contracts, value, lot)} - rows within 50 DTE and
    +-15% of the index close, this index's exchange only."""
    from .h018 import month_nocache
    month_fn = month_fn or month_nocache
    keep = []
    sp = {str(k): v for k, v in spot.items()}
    for ym in months():
        m = month_fn(ym)
        if m is None or not len(m):
            continue
        m = m[(m["symbol"] == ix) & m["type"].isin(["CE", "PE"])]
        if "exch" in m:
            m = m[m["exch"] == EXCH[ix]]
        if not len(m):
            continue
        s = m["day"].map(sp)
        dte = (pd.to_datetime(m["expiry"]) - pd.to_datetime(m["day"])).dt.days
        m = m[s.notna() & (dte >= 0) & (dte <= 50) & ((m["strike"] / s - 1).abs() <= 0.15)]
        keep.append(m[["day", "expiry", "strike", "type", "close", "settle", "contracts", "value", "lot"]].copy())
    if not keep:
        return {}
    a = pd.concat(keep, ignore_index=True)
    return {e: g for e, g in a.groupby("expiry")}


def entries(exps: list[str], days: list[str]) -> list[tuple[str, str, str]]:
    """[(program, expiry, entry day)]: WEEKLY every expiry at DTE closest to 7 (5..9); MONTHLY the last expiry of each
    month at DTE closest to 35 (25..45)."""
    out = []
    monthly = {max(g) for _, g in pd.Series(exps).groupby(pd.Series(exps).str[:7])}
    for e in exps:
        ed = date.fromisoformat(e)
        for prog, lo, hi, tgt in (("WEEKLY", 5, 9, 7), ("MONTHLY", 25, 45, 35)):
            if prog == "MONTHLY" and e not in monthly:
                continue
            c = [(abs((ed - date.fromisoformat(d)).days - tgt), d) for d in days
                 if lo <= (ed - date.fromisoformat(d)).days <= hi]
            if c:
                out.append((prog, e, min(c)[1]))
    return out


def _quotes(g: pd.DataFrame) -> dict:
    return {(r.day, float(r.strike), r.type): r for r in g.itertuples(index=False)}


def _mark(r) -> float | None:
    if r is None:
        return None
    if (r.contracts or 0) > 0 and r.close > 0:
        return float(r.close)
    return float(r.settle) if pd.notna(r.settle) and r.settle > 0 else None


def pick(q: dict, day: str, exp: str, S: float, delta: float, rate: float, step: float):
    """Short call / put strikes with |delta| nearest `delta` among traded OTM contracts."""
    T = P.t_years(pd.Timestamp(f"{day} 15:30"), pd.Timestamp(f"{exp} 15:30"))
    best = {"CE": None, "PE": None}
    for (d, k, ty), r in q.items():
        if d != day or not ((r.contracts or 0) > 0 and r.close > 0):
            continue
        if (ty == "CE" and k <= S) or (ty == "PE" and k >= S):
            continue
        v = P.implied_vol(float(r.close), S, k, T, rate, 1 if ty == "CE" else -1)
        if v is None:
            continue
        d1 = (math.log(S / k) + (rate + v * v / 2) * T) / (v * math.sqrt(T))
        dl = abs(P.norm.cdf(d1) - (0 if ty == "CE" else 1))
        if best[ty] is None or abs(dl - delta) < best[ty][0]:
            best[ty] = (abs(dl - delta), k)
    return (best["CE"][1] if best["CE"] else None), (best["PE"][1] if best["PE"] else None)


def wing(q, day, k, ty, w, step):
    """Traded long strike w points beyond k (up to 2 steps further out if that exact strike did not trade)."""
    sgn = 1 if ty == "CE" else -1
    for extra in (0, 1, 2):
        kk = k + sgn * (w + extra * step)
        r = q.get((day, float(kk), ty))
        if r is not None and (r.contracts or 0) > 0 and r.close > 0:
            return kk
    return None


def legs_for(struct, kc, kcw, kp, kpw):
    c = [(kc, "CE", -1), (kcw, "CE", 1)]
    p = [(kp, "PE", -1), (kpw, "PE", 1)]
    return {"IC": c + p, "CCS": c, "PCS": p}[struct]


def simulate(q, legs, path_days, exp, spot, lot, exch, m=1.0, cm=1.0) -> dict | None:
    """Daily-close P&L path; returns {exit variant: (exit day, why, net Rs)} plus credit / max loss."""
    d0 = path_days[0]
    p0 = [_mark(q.get((d0, float(k), ty))) for k, ty, _ in legs]
    if any(p is None for p in p0):
        return None
    ent = [(p - slip(p, m)) if sg < 0 else (p + slip(p, m)) for p, (_, _, sg) in zip(p0, legs)]
    credit = sum(-sg * e for e, (_, _, sg) in zip(ent, legs))
    if credit <= 0:
        return None
    width = max(abs(legs[i][0] - legs[i + 1][0]) for i in range(0, len(legs), 2))
    maxloss = (width - credit) * lot

    def net_at(prices, settle=False):
        g = ch = 0.0
        for p, e, (_, _, sg) in zip(prices, ent, legs):
            x = p if settle else ((p + slip(p, m)) if sg < 0 else max(p - slip(p, m), 0.0))
            g += sg * (x - e) * lot
            bv, sv = (e * lot, x * lot) if sg > 0 else (x * lot, e * lot)
            ch += C.charges("options", bv, sv, 2, exch) * cm
        return g - ch, g
    marks, last = [], list(p0)
    for u in path_days[1:]:
        if u == exp:
            S = spot.get(date.fromisoformat(u))
            if S is None or not np.isfinite(S):
                break
            intr = [max(0.0, (S - k) if ty == "CE" else (k - S)) for k, ty, _ in legs]
            marks.append((u, *net_at(intr, settle=True), True))
            break
        px = [_mark(q.get((u, float(k), ty))) for k, ty, _ in legs]
        px = [p if p is not None else l_ for p, l_ in zip(px, last)]
        last = px
        marks.append((u, *net_at(px), False))
    if not marks:
        return None
    out = dict(credit=credit * lot, maxloss=maxloss)
    for k_ in STOPS:
        for ex in EXITS:
            res = None
            for u, net, gross, is_exp in marks:
                if is_exp and ex == "before_expiry":
                    break
                if gross >= TP * credit * lot:
                    res = (u, "take_profit", net)
                    break
                if gross <= -k_ * credit * lot:
                    res = (u, "stop", net)
                    break
                res = (u, "time", net)
            if ex == "before_expiry":
                pre = [x for x in marks if not x[3]]
                if res is None and pre:
                    res = (pre[-1][0], "time", pre[-1][1])
            out[(k_, ex)] = res
    return out


def run(ix="NIFTY", month_fn=None, spot=None, reg=None) -> pd.DataFrame:
    spot = R.daily_close(ix) if spot is None else spot
    reg = R.table() if reg is None else reg
    rate = load("kite")["risk_free"]
    chain = load_chain(ix, spot, month_fn)
    days = sorted(str(d) for d in spot.index)
    rows = []
    for prog, exp, d in entries(sorted(chain), days):
        g = chain[exp]
        q = _quotes(g)
        S = float(spot[date.fromisoformat(d)])
        path = [x for x in days if d <= x <= exp]
        if exp not in path:
            path.append(exp)
        rg = reg.loc[date.fromisoformat(d)] if date.fromisoformat(d) in reg.index else None
        base = dict(ix=ix, prog=prog, expiry=exp, entry=d, year=int(d[:4]), dte=(date.fromisoformat(exp) -
                    date.fromisoformat(d)).days, ivr=rg.ivr if rg is not None else np.nan,
                    ivp=rg.ivp if rg is not None else np.nan, vrp=rg.vrp if rg is not None else np.nan,
                    ret20=rg.ret20 if rg is not None else np.nan,
                    event=R.event_between(date.fromisoformat(d), date.fromisoformat(exp)))
        for dl in DELTAS:
            kc, kp = pick(q, d, exp, S, dl, rate, STEP[ix])
            if kc is None or kp is None:
                continue
            for w0 in WINGS:
                w = w0 * WMULT[ix]
                kcw, kpw = wing(q, d, kc, "CE", w, STEP[ix]), wing(q, d, kp, "PE", w, STEP[ix])
                if kcw is None or kpw is None:
                    continue
                r0 = q.get((d, float(kc), "CE"))
                lot, _ = lot_of(r0._asdict())
                if not np.isfinite(lot) or lot <= 0:
                    continue
                for st in STRUCTS:
                    L = legs_for(st, kc, kcw, kp, kpw)
                    a = simulate(q, L, path, exp, spot, lot, EXCH[ix])
                    b = simulate(q, L, path, exp, spot, lot, EXCH[ix], m=2.0, cm=1.5)
                    if a is None:
                        continue
                    for k_ in STOPS:
                        for ex in EXITS:
                            if a.get((k_, ex)) is None:
                                continue
                            u, why, net = a[(k_, ex)]
                            ns = b[(k_, ex)][2] if b and b.get((k_, ex)) else np.nan
                            rows.append(dict(base, delta=dl, wing=w0, struct=st, stop=k_, exit=ex, kc=kc, kp=kp,
                                             lot=lot, credit=a["credit"], maxloss=a["maxloss"], exit_day=u, why=why,
                                             net=net, net_stress=ns, ror=net / a["maxloss"] if a["maxloss"] > 0
                                             else np.nan))
    return pd.DataFrame(rows)


# ---------------- report ----------------
def boot(x, n=5000, seed=21):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 2:
        return (np.nan,) * 3
    m = x[np.random.default_rng(seed).integers(0, len(x), (n, len(x)))].mean(1)
    return tuple(np.percentile(m, [5, 50, 95]))


def max_dd(x):
    eq = np.cumsum(np.asarray(x, float))
    return float(np.max(np.maximum.accumulate(np.r_[0, eq])[1:] - eq)) if len(eq) else 0.0


FILTERS = {"F0 none": lambda t: t.index == t.index,
           "F1 IVR>=50": lambda t: t.ivr >= 50,
           "F2 IVR>=50 + range": lambda t: (t.ivr >= 50) & (t.ret20.abs() < 3),
           "F3 F2 + no event": lambda t: (t.ivr >= 50) & (t.ret20.abs() < 3) & ~t.event.astype(bool),
           "F1b IVP>=50": lambda t: t.ivp >= 50}


def stats(g: pd.DataFrame) -> dict:
    x = g.net.to_numpy(float)
    if len(x) == 0:
        return dict(n=0)
    b = boot(x)
    return dict(n=len(x), mean=x.mean(), lo=b[0], hi=b[2], total=x.sum(), win=100 * (x > 0).mean(),
                dd=max_dd(x), worst=x.min(), ror=100 * np.nanmean(g.ror), credit=g.credit.mean(),
                maxloss=g.maxloss.mean(), h1=g[g.year < SPLIT].net.mean(), h2=g[g.year >= SPLIT].net.mean(),
                stress=g.net_stress.mean(), fits=100 * (g.maxloss <= 25_271).mean(),
                tp=100 * (g.why == "take_profit").mean(), stop=100 * (g.why == "stop").mean())


def fmt(s: dict) -> str:
    if not s.get("n"):
        return "| 0 | - | - | - | - | - | - | - | - | - | - | - | - |"
    return (f"| {s['n']} | {s['mean']:+,.0f} ({s['lo']:+,.0f}..{s['hi']:+,.0f}) | {s['ror']:+.1f}% | {s['total']:+,.0f} | "
            f"{s['win']:.0f}% | {s['dd']:,.0f} | {s['worst']:+,.0f} | {s['credit']:,.0f} / {s['maxloss']:,.0f} | "
            f"{s['h1']:+,.0f} / {s['h2']:+,.0f} | {s['stress']:+,.0f} | {s['tp']:.0f}/{s['stop']:.0f} | {s['fits']:.0f}% |")


HDR = ("| n | Rs/trade (5..95% CI) | return on max loss | total | win | max DD | worst | avg credit / max loss | "
       "2019-22 / 2023-26 | stress | TP/stop % | max loss <= fund |")


def verdict(s: dict, s0: dict) -> str:
    if not s.get("n") or s["n"] < 30:
        return "INCONCLUSIVE (n < 30)"
    ok = s["lo"] > 0 and s["h1"] > 0 and s["h2"] > 0 and s["stress"] > 0 and s["mean"] >= s0.get("mean", -np.inf)
    if ok:
        return "PASS -> forward-paper candidate (real EOD prices; intraday stops unseen)"
    return "KILL" if s["hi"] < 0 else "FAIL (no proven edge)"


def report(t: pd.DataFrame) -> str:
    L = ["# H021 - regime-filtered iron condor / credit spreads on REAL exchange EOD prices (pre-registered)", "",
         "Entry at the entry day's close, marked at every close; fills close -/+ max(Rs 0.5, 1%); full charges per leg; "
         "Rs per lot of the era. Max loss = (wing - credit) x lot (defined-risk margin is about this). TP 50% of credit, "
         "stop at a loss of 2x credit, else exit the day before expiry.", ""]
    for ix, gi in t.groupby("ix"):
        for prog, gp in gi.groupby("prog"):
            L += [f"## {ix} {prog}", "", "| Variant | Filter " + HDR, "|---|---" + "|---" * 12 + "|"]
            prim = gp[(gp.struct == "IC") & (gp.delta == 0.20) & (gp.wing == 200) & (gp.stop == 2.0)
                      & (gp.exit == "before_expiry")]
            s0 = stats(prim)
            v = None
            for fn, f in FILTERS.items():
                s = stats(prim[f(prim)])
                if fn.startswith("F1 "):
                    v = verdict(s, s0)
                L.append(f"| PRIMARY IC 0.20 / W200 | {fn} " + fmt(s))
            for st in ("PCS", "CCS"):
                g = gp[(gp.struct == st) & (gp.delta == 0.20) & (gp.wing == 200) & (gp.stop == 2.0)
                       & (gp.exit == "before_expiry")]
                for fn in ("F0 none", "F1 IVR>=50"):
                    L.append(f"| {st} 0.20 / W200 | {fn} " + fmt(stats(g[FILTERS[fn](g)])))
            sens = gp[FILTERS["F1 IVR>=50"](gp)].groupby(["struct", "delta", "wing", "stop", "exit"]).net.mean()
            L += ["", f"**Verdict ({ix} {prog}, primary with F1): {v}**", "",
                  f"Sensitivity (all {len(sens)} variants with F1): {100 * (sens > 0).mean():.0f}% have mean > 0; "
                  f"best {sens.max():+,.0f}, worst {sens.min():+,.0f}, median {sens.median():+,.0f} Rs/trade.", ""]
            by = prim.assign(ivr_t=R.tercile(prim.ivr))
            L += ["By IVR tercile (primary, no filter): " + ", ".join(
                f"{k} {g.net.mean():+,.0f} (n {len(g)})" for k, g in by.groupby("ivr_t", observed=True)), ""]
    return "\n".join(L)


def main():
    reg = R.table()
    out = []
    for ix in ("NIFTY", "BANKNIFTY", "SENSEX"):
        try:
            t = run(ix, reg=reg)
        except FileNotFoundError:
            continue
        print(ix, len(t), flush=True)
        out.append(t)
    t = pd.concat(out, ignore_index=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    t.to_csv(RESULTS / "H021_trades.csv.gz", index=False)
    (RESULTS / "H021.md").write_text(report(t))
    print((RESULTS / "H021.md").read_text())


if __name__ == "__main__":
    main()
