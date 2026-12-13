"""H022 - expiry-day (0DTE) short premium, intraday (pre-registration: results/atlas_v2/H021_H025_prereg.md).
SEMI-SYNTHETIC prices: Black-Scholes on the real 1-min index with the PREVIOUS day's bhavcopy IV per strike (constant
within the day). Plus a descriptive spot check on our REAL captured 1-min option prices (Dec 2026 expiry days).
  python -m algo.atlas.research.h022 -> results/atlas_v2/H022.md / H022_trades.csv.gz"""
from __future__ import annotations

from datetime import time

import numpy as np
import pandas as pd

from .. import costs as C
from ...research import DATA as IDATA
from ..config import DATA, RESULTS
from ..options import pricing as P
from . import regime as R
from . import trend_options as T

STEP = {"NIFTY": 50, "SENSEX": 100}
WMULT = {"NIFTY": 1, "SENSEX": 3}
START = {"NIFTY": "2019-01-01", "SENSEX": "2024-01-01"}
ENTRIES, EXITS = (time(9, 20), time(10, 0)), (time(15, 15), time(15, 0))
LEG_STOPS, BASKET = (0.3, 0.5), (0.5, 1.0)
SPREAD = 0.005
SPLIT = 2023


def structure(code: str, atm: float, m: int) -> list[tuple[float, str, int]]:
    s = {"SS": [(atm, "CE", -1), (atm, "PE", -1)],
         "SG": [(atm + 100 * m, "CE", -1), (atm - 100 * m, "PE", -1)],
         "IF": [(atm, "CE", -1), (atm, "PE", -1), (atm + 200 * m, "CE", 1), (atm - 200 * m, "PE", 1)],
         "IC": [(atm + 100 * m, "CE", -1), (atm - 100 * m, "PE", -1), (atm + 300 * m, "CE", 1), (atm - 300 * m, "PE", 1)]}
    return s[code]


def fill(p, sg, opening, sp):
    buy = (sg > 0) == opening
    return p * (1 + sp) if buy else p * (1 - sp)


def sim(paths: dict, legs, lot, exch, mode, param, sp=SPREAD, cm=1.0) -> dict:
    """paths[(k, ty)] = dict(o, h, l, c) arrays of option MID prices over the minutes entry..exit, where h / l are the
    option values at the index HIGH / LOW of each minute (for a put the index high gives the option's low).
    mode 'leg': per-leg stop at entry x (1 + param) on each SHORT leg; 'basket': exit all at loss >= param x credit."""
    p0 = [paths[(k, ty)]["o"][0] for k, ty, _ in legs]
    ent = [fill(p, sg, True, sp) for p, (_, _, sg) in zip(p0, legs)]
    credit = sum(-sg * e for e, (_, _, sg) in zip(ent, legs)) * lot
    n = len(paths[(legs[0][0], legs[0][1])]["c"])
    exits = [None] * len(legs)
    why = "time"
    if mode == "leg":
        for i, ((k, ty, sg), p) in enumerate(zip(legs, p0)):
            if sg > 0:
                continue
            a = paths[(k, ty)]
            lvl = p * (1 + param)
            adv = a["h"] if ty == "CE" else a["l"]                 # short call hurts at the index high, put at the low
            hit = np.nonzero(adv[1:] >= lvl)[0]
            if len(hit):
                j = hit[0] + 1
                exits[i] = max(lvl, a["o"][j])
                why = "leg_stop"
    else:
        def gross(idx_field, j):
            g = 0.0
            for (k, ty, sg), e in zip(legs, ent):
                x = fill(paths[(k, ty)][idx_field][j], sg, False, sp)
                g += sg * (x - e) * lot
            return g
        for j in range(1, n):
            worst = min(gross("h", j), gross("l", j))
            if worst <= -param * credit:
                go = gross("o", j)
                if go <= -param * credit:
                    exits = [paths[(k, ty)]["o"][j] for k, ty, _ in legs]
                else:                                               # scale to the stop level for the charges
                    exits = [paths[(k, ty)]["o"][j] for k, ty, _ in legs]
                    exits.append(("basket", -param * credit))
                why = "basket_stop"
                break
    g = ch = 0.0
    forced = None
    if exits and isinstance(exits[-1], tuple):
        forced = exits.pop()[1]
    for i, ((k, ty, sg), e) in enumerate(zip(legs, ent)):
        mid = exits[i] if exits[i] is not None else paths[(k, ty)]["c"][-1]
        x = fill(mid, sg, False, sp)
        g += sg * (x - e) * lot
        bv, sv = (e * lot, x * lot) if sg > 0 else (x * lot, e * lot)
        ch += C.charges("options", bv, sv, 2, exch) * cm
    if forced is not None:
        g = forced
    return dict(net=g - ch, gross=g, credit=credit, why=why)


def day_paths(pr, exp, legs, d1, t_in, t_out):
    """Vectorised Black-Scholes mids per contract over the minutes t_in..t_out (DayPricer IV, constant)."""
    b = d1[(d1.index.time >= t_in) & (d1.index.time < t_out)]
    if len(b) < 5:
        return None, None
    tau = np.maximum((pd.Timestamp(f"{exp} 15:30") - b.index).total_seconds().to_numpy() / 60.0, 1.0) / P.YEAR_MIN
    out = {}
    for k, ty, _ in legs:
        v = pr.iv(exp, k, ty)
        if v is None:
            return None, None
        cp = 1 if ty == "CE" else -1
        f = {x: np.asarray(P.price(b[x].to_numpy(float), float(k), tau, v, pr.r, cp)) for x in ("open", "high", "low",
                                                                                                "close")}
        out[(k, ty)] = dict(o=f["open"], h=f["high"], l=f["low"], c=f["close"])
    return out, b


def vix_flags(day, vixm: pd.Series | None, vixd: pd.Series) -> tuple[float, bool]:
    """VIX at 09:19 and whether it is in the top third of the previous 252 daily closes."""
    if vixm is None:
        return np.nan, False
    v = vixm[(vixm.index.date == day) & (vixm.index.time <= time(9, 19))]
    if v.empty:
        return np.nan, False
    prev = vixd[vixd.index < day].tail(252)
    return float(v.iloc[-1]), bool(len(prev) >= 120 and v.iloc[-1] > prev.quantile(2 / 3))


def open_pricer(Pz, ix, day, d1):
    """H022-R: IV per strike implied from the contract's REAL expiry-day OPEN print and the index open (09:15)."""
    e = Pz.eod_of(str(day))
    if e.empty or "open" not in e:
        return None
    e = e[e["open"] > 0].copy()
    e["close"] = e["open"]
    return T.DayPricer(e, ix, float(d1["open"].iloc[0]), d1.index[0], Pz.r) if len(e) else None


def open_bias(ix="NIFTY", data=None, months=None) -> pd.DataFrame:
    """Previous-day-IV model price at 09:15 vs the REAL expiry-day open print, OTM / ATM strikes, all expiry days."""
    from .h018 import Pricers
    m1, _ = data if data else T.load_index(ix)
    m1 = m1[m1.index >= START[ix]]
    days = sorted(set(m1.index.date))
    Pz = Pricers(ix, m1, days, months)
    rows = []
    for day in days:
        got = Pz.get(day)
        if got is None or got[1][0] != str(day):
            continue
        pr, exps, d1 = got
        e = Pz.eod_of(str(day))
        if e.empty or "open" not in e:
            continue
        e = e[(e["expiry"] == exps[0]) & (e["open"] > 0)].set_index(["strike", "type"])
        S, t0 = float(d1["open"].iloc[0]), d1.index[0]
        atm = round(S / STEP[ix]) * STEP[ix]
        for n in range(4):
            for ty, sg in (("CE", 1), ("PE", -1)):
                k = float(atm + sg * n * STEP[ix])
                if (k, ty) not in e.index:
                    continue
                m = pr.price(exps[0], k, ty, S, t0)
                real = float(e.loc[(k, ty), "open"])
                if m is not None and real > 0:
                    rows.append(dict(ix=ix, day=str(day), steps_otm=n, type=ty, model=m, real=real, ratio=m / real))
    return pd.DataFrame(rows)


def run(ix="NIFTY", data=None, months=None, reg=None, pricing="open") -> pd.DataFrame:
    from .h018 import Pricers
    m1, _ = data if data else T.load_index(ix)
    m1 = m1[m1.index >= START[ix]]
    days = sorted(set(m1.index.date))
    Pz = Pricers(ix, m1, days, months)
    try:
        vixm = pd.read_parquet(IDATA / "INDIAVIX_minute.parquet")["close"]
        vixd = vixm.groupby(vixm.index.date).last()
        vixd.index = pd.Index(vixd.index)
    except Exception:
        vixm, vixd = None, pd.Series(dtype=float)
    closes = m1["close"].groupby(m1.index.date).last()
    rows = []
    for i, day in enumerate(days):
        got = Pz.get(day)
        if got is None:
            continue
        pr, exps, d1 = got
        if exps[0] != str(day) or i == 0:
            continue
        if pricing == "open":
            pr = open_pricer(Pz, ix, day, d1)
            if pr is None:
                continue
        open_ = float(d1["open"].iloc[0])
        gap = 100 * (open_ / float(closes[days[i - 1]]) - 1)
        vix, vix_hi = vix_flags(day, vixm, vixd)
        prev = days[i - 1]
        rg = reg.loc[prev] if reg is not None and prev in reg.index else None
        lot = None
        for t_in in ENTRIES:
            s0 = d1[d1.index.time >= t_in]
            if s0.empty:
                continue
            atm = round(float(s0["open"].iloc[0]) / STEP[ix]) * STEP[ix]
            row = pr.contract(exps[0], atm, "CE")
            if row is None:
                continue
            lot, _ = T.lot_of(row._asdict())
            if not np.isfinite(lot):
                continue
            for code in ("SS", "SG", "IF", "IC"):
                legs = structure(code, atm, WMULT[ix])
                for t_out in EXITS:
                    paths, _ = day_paths(pr, exps[0], legs, d1, t_in, t_out)
                    if paths is None:
                        continue
                    mode, params = ("leg", LEG_STOPS) if code in ("SS", "SG") else ("basket", BASKET)
                    for prm in params:
                        a = sim(paths, legs, lot, T.EXCH[ix], mode, prm)
                        s = sim(paths, legs, lot, T.EXCH[ix], mode, prm, sp=2 * SPREAD, cm=1.5)
                        rows.append(dict(ix=ix, pricing=pricing, day=str(day), year=day.year, struct=code, entry=t_in.strftime("%H:%M"),
                                         exit=t_out.strftime("%H:%M"), stop=prm, lot=lot, gap=gap, vix=vix,
                                         vix_hi=vix_hi, ivr=rg.ivr if rg is not None else np.nan,
                                         ivp=rg.ivp if rg is not None else np.nan,
                                         vrp=rg.vrp if rg is not None else np.nan, net_stress=s["net"], **a))
    return pd.DataFrame(rows)


# ---------------- real captured prices (descriptive) ----------------
def real_check(ix="NIFTY") -> list[dict]:
    root = DATA / "options_1m"
    out = []
    if not root.exists():
        return out
    for dd in sorted(root.iterdir()):
        f = dd / f"{ix}.parquet"
        if not f.exists():
            continue
        try:
            q = pd.read_parquet(f)
        except Exception:
            continue
        q["expiry"] = q["expiry"].astype(str).str[:10]
        day = dd.name
        q = q[q["expiry"] == day]
        if q.empty:
            continue
        sp = dd / f"{ix}_spot.parquet"
        if not sp.exists():
            continue
        s = pd.read_parquet(sp).set_index("time")
        s0 = s[s.index.time >= time(9, 20)]
        if s0.empty:
            continue
        atm = round(float(s0["open"].iloc[0]) / STEP[ix]) * STEP[ix]
        for code, mode, prm in (("IF", "basket", 0.5), ("SS", "leg", 0.3)):
            legs = structure(code, atm, WMULT[ix])
            paths = {}
            for k, ty, sg in legs:
                c = q[(q.strike == k) & (q.type == ty)].set_index("time").sort_index()
                c = c[(c.index.time >= time(9, 20)) & (c.index.time < time(15, 15))]
                if len(c) < 5:
                    paths = None
                    break
                # real option bars: the adverse value of a SHORT leg is its own high, of a LONG leg its own low
                # (conservative: both extremes assumed at once)
                adv = c["high"].to_numpy(float) if sg < 0 else c["low"].to_numpy(float)
                paths[(k, ty)] = dict(o=c["open"].to_numpy(float), c=c["close"].to_numpy(float), h=adv, l=adv)
            if not paths:
                continue
            n = min(len(v["c"]) for v in paths.values())
            paths = {k_: {f: v[f][:n] for f in v} for k_, v in paths.items()}
            lot = 65 if ix == "NIFTY" else 20
            a = sim(paths, legs, lot, T.EXCH[ix], mode, prm, sp=0.0)
            out.append(dict(ix=ix, day=day, struct=code, **a))
    return out


# ---------------- report ----------------
def boot(x, n=5000, seed=22):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 2:
        return (np.nan,) * 3
    m = x[np.random.default_rng(seed).integers(0, len(x), (n, len(x)))].mean(1)
    return tuple(np.percentile(m, [5, 50, 95]))


def max_dd(x):
    eq = np.cumsum(np.asarray(x, float))
    return float(np.max(np.maximum.accumulate(np.r_[0, eq])[1:] - eq)) if len(eq) else 0.0


FILTERS = {"F0 none": lambda t: t.index == t.index, "F1 skip high VIX": lambda t: ~t.vix_hi.astype(bool),
           "F2 F1 + gap < 0.5%": lambda t: ~t.vix_hi.astype(bool) & (t.gap.abs() < 0.5)}


def line(lab, g):
    x = g.net.to_numpy(float)
    if len(x) < 2:
        return f"| {lab} | {len(x)} | - | - | - | - | - | - | - | - | - |"
    b = boot(x)
    return (f"| {lab} | {len(x)} | {x.mean():+,.0f} ({b[0]:+,.0f}..{b[2]:+,.0f}) | {x.sum():+,.0f} | "
            f"{100 * (x > 0).mean():.0f}% | {max_dd(x):,.0f} | {x.min():+,.0f} | {g.credit.mean():,.0f} | "
            f"{g[g.year < SPLIT].net.mean():+,.0f} / {g[g.year >= SPLIT].net.mean():+,.0f} | {g.net_stress.mean():+,.0f} | "
            f"{100 * (g.why != 'time').mean():.0f}% |")


HDR = ["| Variant | n | Rs/trade (5..95% CI) | total | win | max DD | worst | avg credit | 2019-22 / 2023-26 | stress | stopped |",
       "|---|---|---|---|---|---|---|---|---|---|---|"]


PRICING = {"open": "H022-R PRIMARY: IV from the REAL expiry-day OPEN print per strike",
           "prev": "as first registered: previous day's close IV (calendar clock - premiums understated, see bias table)"}


def bias_md(b: pd.DataFrame) -> list[str]:
    if b.empty:
        return []
    L = ["## Pricer check: previous-day-IV model at 09:15 / REAL expiry-day open print (median ratio; 1.00 = exact)", "",
         "| Index | Strike | n | median ratio | 25%..75% |", "|---|---|---|---|---|"]
    for (ix, n), g in b.groupby(["ix", "steps_otm"]):
        q = g.ratio.quantile([0.25, 0.5, 0.75])
        L.append(f"| {ix} | {'ATM' if n == 0 else f'{n} step(s) OTM'} | {len(g)} | {q[0.5]:.2f} | "
                 f"{q[0.25]:.2f}..{q[0.75]:.2f} |")
    return L + [""]


def report(t: pd.DataFrame, real: list, bias: pd.DataFrame | None = None) -> str:
    L = ["# H022 - expiry-day (0DTE) short premium (SEMI-SYNTHETIC intraday prices; pre-registered + H022-R addendum)",
         "", "IV per strike held constant in the day (no intraday IV crush / spike); 0.5% spread each side; full "
         "charges; 1 lot of the era. Iron fly / condor = defined risk; straddle / strangle = naked (margin ~Rs 1-2 "
         "lakh, not fundable with Rs 25k).", ""]
    L += bias_md(bias if bias is not None else pd.DataFrame())
    if "pricing" not in t:
        t = t.assign(pricing="open")
    for (pg, ix), gi in sorted(t.groupby(["pricing", "ix"]), key=lambda kv: (kv[0][0] != "open", kv[0][1])):
        prim = gi[(gi.struct == "IF") & (gi.entry == "09:20") & (gi.exit == "15:15") & (gi.stop == 0.5)]
        sec = gi[(gi.struct == "SS") & (gi.entry == "09:20") & (gi.exit == "15:15") & (gi.stop == 0.3)]
        L += [f"## {ix} expiry days - {PRICING.get(pg, pg)}", ""] + HDR
        for fn, f in FILTERS.items():
            L.append(line(f"PRIMARY iron fly, basket stop 0.5x, {fn}", prim[f(prim)]))
        for fn, f in FILTERS.items():
            L.append(line(f"Short straddle, 30% leg stops, {fn}", sec[f(sec)]))
        p1 = prim[FILTERS["F1 skip high VIX"](prim)].net
        b = boot(p1)
        v = ("INCONCLUSIVE (n < 30)" if len(p1) < 30 else
             "PARK (edge on semi-synthetic prices; needs real-quote validation)"
             if b[0] > 0 and prim[prim.year < SPLIT].net.mean() > 0 and prim[prim.year >= SPLIT].net.mean() > 0
             and prim.net_stress.mean() > 0 else "KILL" if b[2] < 0 else "FAIL (no proven edge)")
        sens = gi[FILTERS["F1 skip high VIX"](gi)].groupby(["struct", "entry", "exit", "stop"]).net.mean()
        L += ["", f"**Verdict ({ix}, {'H022-R' if pg == 'open' else 'first registration'}, primary with F1): {v}**",
              "",
              f"Sensitivity (all {len(sens)} variants, F1): {100 * (sens > 0).mean():.0f}% have mean > 0; best "
              f"{sens.max():+,.0f}, worst {sens.min():+,.0f}.", "",
              "| Structure | Rs/trade by variant (F1) |", "|---|---|"]
        for st, g in sens.groupby(level=0):
            L.append(f"| {st} | " + ", ".join(f"{e}->{x} stop {s:g}: {v_:+,.0f}" for (_, e, x, s), v_ in g.items()) + " |")
        L.append("")
    if real:
        L += ["## Spot check on REAL captured 1-min option prices (no spread added; descriptive, n tiny)", "",
              "| Index | Day | Structure | net Rs | credit | exit |", "|---|---|---|---|---|---|"]
        L += [f"| {r['ix']} | {r['day']} | {r['struct']} | {r['net']:+,.0f} | {r['credit']:,.0f} | {r['why']} |"
              for r in real]
    return "\n".join(L)


def main():
    reg = R.table()
    out, real, bias = [], [], []
    for ix in ("NIFTY", "SENSEX"):
        try:
            bias.append(open_bias(ix))
            for pg in ("open", "prev"):
                t = run(ix, reg=reg, pricing=pg)
                print(ix, pg, len(t), flush=True)
                out.append(t)
        except FileNotFoundError:
            continue
        real += real_check(ix)
    t = pd.concat(out, ignore_index=True)
    b = pd.concat(bias, ignore_index=True) if bias else pd.DataFrame()
    RESULTS.mkdir(parents=True, exist_ok=True)
    t.to_csv(RESULTS / "H022_trades.csv.gz", index=False)
    b.to_csv(RESULTS / "H022_pricer_bias.csv", index=False)
    (RESULTS / "H022.md").write_text(report(t, real, b))
    print((RESULTS / "H022.md").read_text())


if __name__ == "__main__":
    main()
