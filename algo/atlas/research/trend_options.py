"""H014 - the LIVE afternoon-trend rule (algo/live.trend) traded as its real option, 2019+ (pre-registration:
results/atlas_v2/H014_trend_as_options_prereg.md). Option prices are SEMI-SYNTHETIC (algo/atlas/options/semisynth.py).
Runs on Actions (index minute data decrypted from git + EOD Release assets).
  python -m algo.atlas.research.trend_options -> results/atlas_v2/H014_trend_as_options.md / H014_trades.csv.gz"""
from __future__ import annotations

import os
from datetime import time

import numpy as np
import pandas as pd

from ...live import cap_price
from ...research import DATA
from .. import costs
from ..config import RESULTS, load
from ..data.chain import eod_month
from ..options.semisynth import DayPricer
from . import mgmt_ab as M
from .stockopt_vs_cash import lot_of

MOVE = 0.012
STEP = {"NIFTY": 50, "BANKNIFTY": 100, "SENSEX": 100}
EXCH = {"NIFTY": "NSE", "BANKNIFTY": "NSE", "SENSEX": "BSE"}
START = {"NIFTY": "2019-01-01", "BANKNIFTY": "2019-01-01", "SENSEX": "2024-01-01"}
CAP = 0.05 * 25_271.35
SPREAD = 0.005
SPLIT = 2023
# Audit B04/B11 (owner-approved 14 Dec): which IV the semi-synthetic pricer uses.
#   "entry"  (default): only what is known at entry - expiry day: IV from that day's REAL open print + index open
#            (B04: the previous day's IV understated expiry-day premiums 0.21-0.59x); other days: the previous
#            trading day's close (B11: same-day close IV is not known at 13:30).
#   "legacy": the pre-audit method (expiry day: previous-day IV; other days: that day's close) - reproduces the
#            original H014/H019/H020/H024/H025/H026 numbers.
ANCHOR = os.environ.get("ATLAS_ANCHOR", "entry")


def load_index(ix: str):
    m1 = pd.read_parquet(DATA / f"{ix}_minute.parquet")[["open", "high", "low", "close"]]
    m1 = m1[(m1.index.time >= time(9, 15)) & (m1.index.time <= time(15, 29))]
    m5 = pd.read_parquet(DATA / f"{ix}_5minute.parquet")[["open", "high", "low", "close"]]
    m5 = m5[(m5.index.time >= time(9, 15)) & (m5.index.time <= time(15, 25))]
    return m1, m5


def signal(b5: pd.DataFrame):
    """Live rule at 13:30 on the completed 5-minute bars (stamped <= 13:25)."""
    b = b5[b5.index.time <= time(13, 25)]
    if len(b) < 40:
        return None
    o0, c = float(b["open"].iloc[0]), float(b["close"].iloc[-1])
    vwap = float(((b["high"] + b["low"] + b["close"]) / 3).mean())
    mv = c / o0 - 1
    side = 1 if (mv >= MOVE and c > vwap) else -1 if (mv <= -MOVE and c < vwap) else 0
    if not side:
        return None
    stop = min(vwap, float(b["low"].tail(4).min())) if side > 0 else max(vwap, float(b["high"].tail(4).max()))
    return dict(side=side, c=c, vwap=vwap, move=mv, idx_stop=stop)


def features(b5: pd.DataFrame, prev5: pd.DataFrame | None, side: int) -> dict:
    """H015 trend-quality features from the 5-minute bars stamped <= 13:25 (what is known at 13:30) only."""
    b = b5[b5.index.time <= time(13, 25)]
    o0, c = float(b["open"].iloc[0]), float(b["close"].iloc[-1])
    path = np.r_[o0, b["close"].to_numpy(float)]
    er = abs(c - o0) / max(np.abs(np.diff(path)).sum(), 1e-9)
    tp = ((b["high"] + b["low"] + b["close"]) / 3).to_numpy(float)
    vw = np.cumsum(tp) / np.arange(1, len(tp) + 1)                        # running VWAP, bar by bar
    sgn = np.sign(b["close"].to_numpy(float) - vw)
    sgn = sgn[sgn != 0]
    crosses = int((sgn[1:] != sgn[:-1]).sum()) if len(sgn) > 1 else 0
    hi, lo = float(b["high"].max()), float(b["low"].min())
    hold = ((c - lo) if side > 0 else (hi - c)) / max(hi - lo, 1e-9)
    orb = b[b.index.time < time(9, 45)]
    orb_ok = bool(c > orb["high"].max()) if side > 0 else bool(c < orb["low"].min())
    pd_ok = None
    if prev5 is not None and len(prev5):
        pd_ok = bool(c > prev5["high"].max()) if side > 0 else bool(c < prev5["low"].min())
    return dict(er=er, vwap_x=crosses, hold=hold, prior_brk=pd_ok, orb_brk=orb_ok)


def exp_type(exps_listed, exp: str) -> str:
    """monthly = the last listed expiry of its calendar month; weekly otherwise."""
    same = [x for x in exps_listed if x[:7] == exp[:7]]
    return "monthly" if exp == max(same) else "weekly"


def trade(ix: str, day, m1: pd.DataFrame, sig: dict, pr: DayPricer, exp: str, eod_row, spread=SPREAD,
          cost_mult=1.0, strike=None) -> dict:
    side = sig["side"]
    typ = "CE" if side > 0 else "PE"
    strike = strike if strike is not None else round(sig["c"] / STEP[ix]) * STEP[ix] - side * STEP[ix]
    lot, est = lot_of(eod_row._asdict() if hasattr(eod_row, "_asdict") else eod_row)
    path = m1[(m1.index >= pd.Timestamp(f"{day} 13:30")) & (m1.index <= pd.Timestamp(f"{day} 15:14"))]
    if path.empty or not lot or not np.isfinite(lot):
        return dict(skip="no path or lot")
    t0 = path.index[0]
    p0 = pr.price(exp, strike, typ, float(path["open"].iloc[0]), t0)
    if p0 is None:
        return dict(skip="IV not recoverable (contract not traded / outside bounds)")
    entry = p0 * (1 + spread)
    cap_px = cap_price(entry, lot, CAP)
    exit_, why, t_x = None, "15:15", None
    for t, b in path.iterrows():
        adverse = b["low"] if side > 0 else b["high"]
        pa = pr.price(exp, strike, typ, float(adverse), t)
        if t > t0 and pa is not None and pa * (1 - spread) <= cap_px:
            exit_, why, t_x = cap_px, "loss_cap", t
            break
        if (side > 0 and b["close"] < sig["idx_stop"]) or (side < 0 and b["close"] > sig["idx_stop"]):
            exit_, why, t_x = pr.price(exp, strike, typ, float(b["close"]), t) * (1 - spread), "index_stop", t
            break
    if exit_ is None:
        t_x = path.index[-1]
        exit_ = pr.price(exp, strike, typ, float(path["close"].iloc[-1]), t_x) * (1 - spread)
    ch = costs.charges("options", entry * lot, exit_ * lot, 2, EXCH[ix]) * cost_mult
    s_exit = float(m1.loc[t_x, "close"])
    return dict(contract=f"{ix} {exp} {strike:g}{typ}", lot=lot, lot_est=est, entry=entry, exit=exit_, why=why,
                net=(exit_ - entry) * lot - ch, charges=ch, gross=(exit_ - entry) * lot,
                idx_pts=side * (s_exit - float(path["open"].iloc[0])), premium=entry * lot, source="semi_synthetic")


def anchor_pricer(eod_of, g1, days, i, ix, r, dte, anchor=None):
    """(DayPricer | None, label) for days[i] under ANCHOR (see above). g1: {date: that day's 1-min index bars}."""
    anchor = anchor or ANCHOR
    day = days[i]
    d1 = g1.get(day)
    pday = days[i - 1] if i else None
    p1, pe = (g1.get(pday), eod_of(str(pday))) if pday else (None, pd.DataFrame())
    prev = None if p1 is None or p1.empty or pe.empty else DayPricer(pe, ix, float(p1["close"].iloc[-1]), p1.index[-1], r)
    if anchor == "legacy":
        if dte == 0:
            return (prev, "prev_day") if prev else (None, "no previous-day anchor")
        return DayPricer(eod_of(str(day)), ix, float(d1["close"].iloc[-1]), d1.index[-1], r), "same_day"
    if anchor != "entry":
        raise ValueError(f"ATLAS_ANCHOR must be entry or legacy, not {anchor!r}")
    if dte == 0:
        e = eod_of(str(day))
        if len(e) and "open" in e:
            e = e[e["open"] > 0].copy()
            e["close"] = e["open"]
            if len(e):
                return DayPricer(e, ix, float(d1["open"].iloc[0]), d1.index[0], r), "open_print"
        return None, "no expiry-day open print"
    return (prev, "prev_close") if prev else (None, "no previous-day anchor")


def _eod_index(months, ix):
    """{day: that index's option rows} per month, built once (month files hold every symbol)."""
    cache = {}

    def get(day: str) -> pd.DataFrame:
        ym = day[:7]
        if ym not in cache:
            e = months(ym)
            e = e[(e["symbol"] == ix) & e["type"].isin(["CE", "PE"])] if len(e) else e
            e = e[e["exch"] == EXCH[ix]] if len(e) and "exch" in e else e
            cache[ym] = {d: g for d, g in e.groupby("day")} if len(e) else {}
        return cache[ym].get(day, pd.DataFrame())
    return get


def run(spread=SPREAD, cost_mult=1.0, months=eod_month, indices=("NIFTY", "BANKNIFTY", "SENSEX"), data=None,
        itm=1, scope="live", feats=False):
    """itm: strikes in the money (1 = live, 0 = ATM, -1 = 1 OTM). scope: "live" = expiry day or the day before
    (the live rule); "all" = every day (research only; nearest expiry). feats: add H015 features."""
    r = load("kite")["risk_free"]
    rows = []
    for ix in indices:
        try:
            m1, m5 = data[ix] if data else load_index(ix)
        except FileNotFoundError:
            continue
        g1 = {d: g for d, g in m1.groupby(m1.index.date)}
        g5 = {d: g for d, g in m5.groupby(m5.index.date)}
        eod_of = _eod_index(months, ix)
        days = sorted(g5)
        for i, day in enumerate(days):
            if str(day) < START[ix]:
                continue
            sig = signal(g5[day])                       # index bars up to 13:25 only
            if not sig:
                continue
            d1 = g1.get(day)
            e_day = eod_of(str(day))
            if d1 is None or d1.empty or e_day.empty:
                continue
            nxt = str(days[i + 1]) if i + 1 < len(days) else None
            exps = sorted(x for x in e_day["expiry"].unique() if x >= str(day))
            if not exps:
                continue
            live_day = exps[0] in (str(day), nxt)
            if scope == "live" and not live_day:
                continue
            dte = (pd.Timestamp(exps[0]) - pd.Timestamp(day)).days
            base = dict(index=ix, day=str(day), year=day.year, side=sig["side"], move=sig["move"], dte=dte,
                        live_day=live_day, itm=itm)
            if feats:
                base.update(features(g5[day], g5.get(days[i - 1]) if i else None, sig["side"]),
                            exp_type=exp_type(exps, exps[0]))
            pr, lab = anchor_pricer(eod_of, g1, days, i, ix, r, dte)        # audit B04/B11
            base["anchor"] = lab
            if pr is None:
                rows.append(dict(base, skip=lab))
                continue
            typ = "CE" if sig["side"] > 0 else "PE"
            strike = round(sig["c"] / STEP[ix]) * STEP[ix] - itm * sig["side"] * STEP[ix]
            row = pr.contract(exps[0], strike, typ)
            if row is None:
                rows.append(dict(base, skip="strike not in bhavcopy"))
                continue
            rows.append(dict(base, **trade(ix, day, d1, sig, pr, exps[0], row._asdict(), spread, cost_mult, strike)))
    return pd.DataFrame(rows)


def gate_index() -> str:
    f = RESULTS / "pricer_validation.csv"
    if not f.exists():
        return "NOT MET (no validation data)"
    v = pd.read_csv(f)
    if "dte" not in v:
        return "NOT MET (no days-to-expiry split yet)"
    v = v[v.underlying.isin(["NIFTY", "SENSEX"]) & v.bucket.isin(["ATM (<1%)", "near (1-3%)"])
          & v.dte.isin(["expiry day", "1 day"])]
    days = v.day.nunique()
    if days < 5:
        return f"NOT MET ({days} capture days with expiry/pre-expiry index minutes < 5)"
    err, bias = v.median_abs_err_pct.median(), v.median_bias_pct.median()
    return f"{'PASS' if err <= 5 and abs(bias) <= 3 else 'FAIL'} (median abs error {err:.1f}%, bias {bias:+.1f}%, {days} days)"


def report(t: pd.DataFrame, s: pd.DataFrame, gate: str) -> str:
    ok = t[t["skip"].isna()] if "skip" in t else t
    x = ok["net"].to_numpy()
    halves = {"2019-2022": (ok.year < SPLIT).to_numpy(), "2023-2026": (ok.year >= SPLIT).to_numpy()}
    ci = {h: M.boot(x[m]) for h, m in halves.items()}
    n = {h: int(m.sum()) for h, m in halves.items()}
    sok = s[s["skip"].isna()] if "skip" in s else s
    smean = sok["net"].mean() if len(sok) else float("nan")
    full = M.boot(x)
    keep = gate.startswith("PASS") and all(ci[h][0] > 0 for h in ci) and smean > 0 and all(v >= 30 for v in n.values())
    v = "KEEP" if keep else ("KILL" if full[2] < 0 and len(x) >= 30 else "PARK-INCONCLUSIVE")
    g, c = ok["gross"].sum(), ok["charges"].sum()
    L = ["# H014 - live afternoon-trend rule traded as its option (SEMI-SYNTHETIC prices)", "",
         f"**1. Verdict: {v}**  (pricer gate, index expiry/pre-expiry: {gate})", "",
         f"**2. Number that matters:** Rs {x.mean():+,.0f} per trade after all costs, n = {len(x)} (bootstrap 5/50/95 "
         f"{full[0]:+,.0f} / {full[1]:+,.0f} / {full[2]:+,.0f}); halves n={n}, CI "
         + "; ".join(f"{h} {c_[0]:+,.0f}..{c_[2]:+,.0f}" for h, c_ in ci.items())
         + f"; stress (1% spread, charges x1.5): {smean:+,.0f}", "",
         ("Expiry-day trades price from the PREVIOUS day's closing IV (the expiry-day close is ~intrinsic)." if ANCHOR == "legacy"
          else "IV known at entry (audit B04/B11): expiry days from that day's real open print, other days from the "
               "previous close."), "",
         "**3. What would make it wrong:** the measured repricing error on expiry/pre-expiry index minutes is larger "
         "than the per-trade edge, or the next 30 live trend signals average below 0.", "",
         f"**4. Cost drag:** charges = {100 * c / g:.0f}% of gross" if g > 0 else "**4. Cost drag:** gross <= 0",
         "", f"**5. Sample:** {len(x)} trades - " + ("enough for a verdict" if min(n.values()) >= 30 else
                                                    "below 30 in a half: INCONCLUSIVE by rule"), "",
         "| Index | n | mean net | win % | total | exits (stop / cap / 15:15) |", "|---|---|---|---|---|---|"]
    for ix, gq in ok.groupby("index"):
        w = gq.why.value_counts()
        L.append(f"| {ix} | {len(gq)} | {gq.net.mean():+,.0f} | {100 * (gq.net > 0).mean():.0f} | {gq.net.sum():+,.0f} | "
                 f"{w.get('index_stop', 0)} / {w.get('loss_cap', 0)} / {w.get('15:15', 0)} |")
    L += ["", "| Days to expiry | n | mean net |", "|---|---|---|"]
    for d, gq in ok.groupby("dte"):
        L.append(f"| {d} | {len(gq)} | {gq.net.mean():+,.0f} |")
    L += ["", "| Year | n | mean net |", "|---|---|---|"]
    for y, gq in ok.groupby("year"):
        L.append(f"| {y} | {len(gq)} | {gq.net.mean():+,.0f} |")
    sk = t["skip"].value_counts() if "skip" in t else pd.Series(dtype=int)
    L += ["", "Skipped signals: " + (", ".join(f"{k}: {v_}" for k, v_ in sk.items()) or "none"),
          "", "**6. Tested and rejected:** nothing - one pre-registered run (the futures version was rejected on 6 Dec, H001)."]
    return "\n".join(L)


def main():
    t = run()
    s = run(spread=2 * SPREAD, cost_mult=1.5)
    RESULTS.mkdir(parents=True, exist_ok=True)
    t.to_csv(RESULTS / "H014_trades.csv.gz", index=False)
    (RESULTS / "H014_trend_as_options.md").write_text(report(t, s, gate_index()))
    print((RESULTS / "H014_trend_as_options.md").read_text()[:2500])


if __name__ == "__main__":
    main()
