"""H033 - H029's straddle-on-cheap-IV rule on F&O STOCK options, REAL exchange EOD prices.
Pre-registration (fixed before any result): results/atlas_v2/H033_prereg.md.
  python -m algo.atlas.research.h033 -> results/atlas_v2/H033.md, H033_trades.csv.gz"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

from .. import costs as C
from ..config import RESULTS, load

IVP_MAX, DTE, TARGET, TIME_DTE = 20, (30, 50), 1.5, 10
LOOK, MIN_HIST, GUARD = 252, 120, 0.25
SLIP, SLIP_MIN = 0.02, 0.05
SPLIT, SEED = 2023, 33


def months():
    return [f"{y}-{m:02d}" for y in range(2019, 2027) for m in range(1, 13)]


def slip(p, m=1.0):
    return max(SLIP_MIN, SLIP * p) * m


def bs(S, K, T, v, r, cp):
    st = v * np.sqrt(T)
    d1 = (np.log(S / K) + (r + 0.5 * v * v) * T) / st
    d2 = d1 - st
    return np.where(cp > 0, S * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2),
                    K * np.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1))


def vec_iv(px, S, K, T, r, cp, lo=0.01, hi=5.0, it=60):
    """Vectorised implied vol by bisection; NaN outside no-arbitrage bounds."""
    px, S, K, T, cp = (np.asarray(x, float) for x in (px, S, K, T, cp))
    intr = np.maximum(0.0, cp * (S - K * np.exp(-r * T)))
    ok = np.isfinite(px) & (px > intr + 1e-9) & (px < np.where(cp > 0, S, K)) & (T > 0)
    a, b = np.full(px.shape, lo), np.full(px.shape, hi)
    for _ in range(it):
        m = 0.5 * (a + b)
        f = bs(S, K, T, m, r, cp) - px
        a, b = np.where(f < 0, m, a), np.where(f < 0, b, m)
    out = 0.5 * (a + b)
    out[~ok | (out > hi * 0.999)] = np.nan
    return out


def _yrs(day, exp):
    return np.maximum((pd.to_datetime(exp) - pd.to_datetime(day)).dt.days.to_numpy(float), 1 / 24) / 365.0 + 0


def month_tables(m: pd.DataFrame, r: float):
    """-> (spot rows [symbol, day, S], atm rows [symbol, day, expiry, strike, S, iv, ce, pe, lot])."""
    if m is None or not len(m) or "instrument" not in m:
        return pd.DataFrame(), pd.DataFrame()
    m = m[m["exch"] == "NSE"]
    f = m[(m["instrument"] == "FUTSTK") & (m["expiry"] >= m["day"])]
    f = f[f["close"] > 0].sort_values(["symbol", "day", "expiry"]).drop_duplicates(["symbol", "day"])
    T = _yrs(f["day"], f["expiry"])
    spot = pd.DataFrame(dict(symbol=f["symbol"].to_numpy(), day=f["day"].to_numpy(),
                             S=f["close"].to_numpy(float) * np.exp(-r * T)))
    o = m[(m["instrument"] == "OPTSTK") & m["type"].isin(["CE", "PE"])]
    dte = (pd.to_datetime(o["expiry"]) - pd.to_datetime(o["day"])).dt.days
    o = o[(dte >= DTE[0]) & (dte <= DTE[1]) & (o["contracts"].fillna(0) > 0) & (o["close"] > 0)]
    if not len(o):
        return spot, pd.DataFrame()
    w = o.pivot_table(index=["symbol", "day", "expiry", "strike"], columns="type",
                      values=["close", "contracts", "value", "lot"], aggfunc="last")
    w.columns = [f"{a}_{b}" for a, b in w.columns]
    w = w.dropna(subset=["close_CE", "close_PE"]).reset_index().merge(spot, on=["symbol", "day"])
    if not len(w):
        return spot, pd.DataFrame()
    w["dist"] = (w["strike"] - w["S"]).abs()
    w = w.sort_values("dist").drop_duplicates(["symbol", "day", "expiry"])
    w = w.sort_values("expiry").drop_duplicates(["symbol", "day"])        # one 30-50 DTE monthly per stock-day
    T = _yrs(w["day"], w["expiry"])
    ivc = vec_iv(w["close_CE"], w["S"], w["strike"], T, r, np.ones(len(w)))
    ivp = vec_iv(w["close_PE"], w["S"], w["strike"], T, r, -np.ones(len(w)))
    lot = w.get("lot_CE")
    if lot is None:
        lot = pd.Series(np.nan, index=w.index)
    alt = (w["value_CE"] / (w["contracts_CE"] * (w["strike"] + w["close_CE"]))).round()
    lot = lot.where(lot > 0, alt)
    atm = pd.DataFrame(dict(symbol=w["symbol"], day=w["day"], expiry=w["expiry"], strike=w["strike"], S=w["S"],
                            iv=(ivc + ivp) / 2, ce=w["close_CE"], pe=w["close_PE"], lot=lot)).dropna(subset=["iv"])
    return spot, atm


def features(spot: pd.DataFrame, atm: pd.DataFrame) -> pd.DataFrame:
    """Per stock-day: S, HV20, the 20-session max |return| (corporate-action guard), ATM IV and its percentile."""
    s = spot.sort_values(["symbol", "day"]).copy()
    g = s.groupby("symbol")["S"]
    s["ret"] = g.pct_change()
    s["lr"] = np.log(s["S"]).groupby(s["symbol"]).diff()
    s["hv20"] = s.groupby("symbol")["lr"].transform(lambda x: x.rolling(20).std() * np.sqrt(252))
    s["jump20"] = s.groupby("symbol")["ret"].transform(lambda x: x.abs().rolling(20, min_periods=1).max())
    a = atm.sort_values(["symbol", "day"]).copy()
    a["ivpct"] = a.groupby("symbol")["iv"].transform(
        lambda x: x.rolling(LOOK, min_periods=MIN_HIST).apply(lambda v: 100 * (v[:-1] < v[-1]).mean(), raw=True))
    return a.merge(s[["symbol", "day", "hv20", "jump20"]], on=["symbol", "day"], how="left")


def candidates(f: pd.DataFrame, sessions: dict) -> pd.DataFrame:
    """PRIMARY (filtered, one position per stock decided later) and CONTROL (first session of each month)."""
    f = f.copy()
    f["primary"] = (f["ivpct"] <= IVP_MAX) & (f["iv"] < f["hv20"]) & (f["jump20"] <= GUARD)
    first = f.groupby(["symbol", f["day"].str[:7]])["day"].transform("min") == f["day"]
    f["control"] = first & (f["jump20"].fillna(0) <= GUARD)
    return f[f["primary"] | f["control"]]


def gather_marks(keys: pd.DataFrame, month_fn) -> dict:
    """{(symbol, expiry, strike, type): {day: (mark, traded)}} for the needed contracts only."""
    need = set(map(tuple, keys[["symbol", "expiry", "strike"]].to_numpy()))
    syms = set(keys["symbol"])
    out = {}
    for ym in months():
        m = month_fn(ym)
        if m is None or not len(m) or "instrument" not in m:
            continue
        o = m[(m["instrument"] == "OPTSTK") & (m["exch"] == "NSE") & m["symbol"].isin(syms) &
              m["type"].isin(["CE", "PE"])]
        for r in o.itertuples(index=False):
            k = (r.symbol, r.expiry, float(r.strike))
            if k not in need:
                continue
            tr = (r.contracts or 0) > 0 and r.close > 0
            mk = float(r.close) if tr else (float(r.settle) if pd.notna(r.settle) and r.settle > 0 else None)
            if mk is not None:
                out.setdefault(k + (r.type,), {})[r.day] = (mk, tr)
    return out


def simulate(c, marks, sess: list, Smap: dict, r=None):
    """One straddle. c: candidate row. Fill at the next session's close; exits fill at the next close. -> dict."""
    sym, exp, K = c.symbol, c.expiry, float(c.strike)
    mc, mp = marks.get((sym, exp, K, "CE"), {}), marks.get((sym, exp, K, "PE"), {})
    later = [d for d in sess if d > c.day]
    if not later:
        return dict(drop="no next session")
    fill = later[0]
    if fill > exp or not (mc.get(fill, (0, False))[1] and mp.get(fill, (0, False))[1]):
        return dict(drop="not traded at fill")
    e = (mc[fill][0], mp[fill][0])
    v0 = sum(e)
    path = [d for d in later[1:] if d <= exp]
    why, x, xday, miss, settle = None, None, None, 0, False
    prevS = Smap.get((sym, fill))
    last = list(e)
    for d in path:
        S = Smap.get((sym, d))
        if S is not None and prevS is not None and abs(S / prevS - 1) > GUARD:
            return dict(drop="corporate action during hold")
        prevS = S if S is not None else prevS
        if d == exp:
            if S is None:
                return dict(drop="no expiry price")
            x, xday, settle = (max(0.0, S - K), max(0.0, K - S)), d, True
            why = why or "expiry"
            break
        a, b = mc.get(d), mp.get(d)
        miss = miss + 1 if (a is None or b is None) else 0
        if miss >= 2:
            return dict(drop="missing marks")
        cur = (a[0] if a else last[0], b[0] if b else last[1])
        last = list(cur)
        if why is not None:
            x, xday = cur, d
            break
        if sum(cur) >= TARGET * v0:
            why = "target"
        elif (pd.Timestamp(exp) - pd.Timestamp(d)).days <= TIME_DTE:
            why = "time"
    if x is None:
        return dict(drop="open at data end")
    return dict(fill=fill, exit_day=xday, why=why, e=e, x=x, settle=settle, v0=v0)


def cost(t: dict, lot: float, m=1.0, cm=1.0) -> float:
    g = ch = 0.0
    for p, x in zip(t["e"], t["x"]):
        ef = p + slip(p, m)
        xf = x if t["settle"] else max(x - slip(x, m), 0.0)
        g += (xf - ef) * lot
        ch += C.charges("options", ef * lot, xf * lot, 2, "NSE") * cm
    return g - ch


def run(month_fn=None, r=None) -> tuple[pd.DataFrame, dict]:
    from .h018 import month_nocache
    month_fn = month_fn or month_nocache
    r = load("kite")["risk_free"] if r is None else r
    sp, at = [], []
    for ym in months():
        s, a = month_tables(month_fn(ym), r)
        if len(s):
            sp.append(s)
        if len(a):
            at.append(a)
        print(f"[h033] pass 1 {ym}", flush=True)
    spot, atm = pd.concat(sp, ignore_index=True), pd.concat(at, ignore_index=True)
    sess = {k: sorted(g["day"].tolist()) for k, g in spot.groupby("symbol")}
    Smap = dict(zip(zip(spot["symbol"], spot["day"]), spot["S"]))
    cand = candidates(features(spot, atm), sess)
    marks = gather_marks(cand, month_fn)
    rows, drops = [], {}
    for run_ in ("primary", "control"):
        busy = {}
        for c in cand[cand[run_]].sort_values(["day", "symbol"]).itertuples(index=False):
            if run_ == "primary" and busy.get(c.symbol, "") >= c.day:
                continue
            t = simulate(c, marks, sess.get(c.symbol, []), Smap)
            if "drop" in t:
                drops[(run_, t["drop"])] = drops.get((run_, t["drop"]), 0) + 1
                continue
            lot = float(c.lot) if pd.notna(c.lot) and c.lot > 0 else np.nan
            if not np.isfinite(lot):
                drops[(run_, "no lot")] = drops.get((run_, "no lot"), 0) + 1
                continue
            if run_ == "primary":
                busy[c.symbol] = t["exit_day"]
            rows.append(dict(run=run_, symbol=c.symbol, day=c.day, entry=t["fill"], exit_day=t["exit_day"],
                             year=int(c.day[:4]), month=c.day[:7], exp=c.expiry, strike=c.strike, iv=c.iv,
                             hv20=c.hv20, ivpct=c.ivpct, why=t["why"], lot=lot, debit=t["v0"] * lot,
                             net=cost(t, lot), net_stress=cost(t, lot, 2.0, 1.5),
                             mid_gross=(sum(t["x"]) - t["v0"]) * lot))
    return pd.DataFrame(rows), drops


# ---------------- report ----------------
def cluster_boot(g: pd.DataFrame, n=5000, seed=SEED):
    """5-95% CI of the mean P&L per trade, resampling entry MONTHS."""
    by = [x["net"].to_numpy(float) for _, x in g.groupby("month")]
    if len(by) < 2:
        return (np.nan,) * 3
    s = np.array([x.sum() for x in by])
    c = np.array([len(x) for x in by])
    idx = np.random.default_rng(seed).integers(0, len(by), (n, len(by)))
    m = s[idx].sum(1) / c[idx].sum(1)
    return tuple(np.percentile(m, [5, 50, 95]))


def stats(g: pd.DataFrame) -> dict:
    if not len(g):
        return dict(n=0)
    g = g.sort_values("exit_day")
    x = g["net"].to_numpy(float)
    eq = np.cumsum(x)
    w, l_ = x[x > 0].sum(), -x[x < 0].sum()
    b = cluster_boot(g)
    h1, h2 = x[(g.year < SPLIT).to_numpy()], x[(g.year >= SPLIT).to_numpy()]
    return dict(n=len(x), months=g["month"].nunique(), stocks=g["symbol"].nunique(), total=x.sum(), mean=x.mean(),
                med=float(np.median(x)), lo=b[0], hi=b[2], win=100 * (x > 0).mean(), pf=w / l_ if l_ > 0 else np.inf,
                dd=float(np.max(np.maximum.accumulate(np.r_[0, eq])[1:] - eq)),
                h1=h1.mean() if len(h1) else np.nan, h2=h2.mean() if len(h2) else np.nan,
                stress=g["net_stress"].mean(), debit=g["debit"].median())


def f_(v, fmt="{:+,.0f}"):
    return "-" if v is None or (isinstance(v, float) and not np.isfinite(v)) else fmt.format(v)


def verdict(p: dict, c: dict) -> str:
    if p.get("n", 0) < 30:
        return f"INCONCLUSIVE (n = {p.get('n', 0)} < 30)"
    ok = (p["lo"] > 0 and p["h1"] > 0 and p["h2"] > 0 and p["stress"] > 0 and p["mean"] > c.get("mean", np.inf)
          and p["months"] >= 30)
    return "PASS (supports H029; forward-paper candidate only)" if ok else "FAIL -> KILL"


def report(t: pd.DataFrame, drops: dict) -> str:
    L = ["# H033 - straddle on cheap IV (H029 rule) on F&O STOCK options", "",
         "Pre-registered 15 Dec 2026 (results/atlas_v2/H033_prereg.md). REAL NSE EOD prices; ATM straddle, monthly "
         "expiry 30-50 DTE; PRIMARY = stock's own ATM-IV percentile <= 20 AND ATM IV < HV20 (corporate-action guard); "
         "exit 1.5x debit or 10 DTE; decision at a close, fill at the next close; slippage max(Rs 0.05, 2%) per leg per "
         "side + full charges; stress = slippage x2, charges x1.5. CONTROL = the same straddle on every stock on the "
         "first session of each month. CI = cluster bootstrap over entry months.", "",
         "| Run | n | entry months | stocks | Net PnL | Win % | PF | Max DD | Rs/trade (cluster 5..95% CI) | median | "
         "before / from 2023 | stress | median debit |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    S = {}
    for run_ in ("primary", "control"):
        s = stats(t[t.run == run_]) if len(t) else dict(n=0)
        S[run_] = s
        if not s.get("n"):
            L.append(f"| {run_} | 0 | | | | | | | | | | | |")
            continue
        L.append(f"| {run_} | {s['n']} | {s['months']} | {s['stocks']} | {f_(s['total'])} | {s['win']:.0f}% | "
                 f"{f_(s['pf'], '{:.2f}')} | {f_(s['dd'], '{:,.0f}')} | {f_(s['mean'])} ({f_(s['lo'])}..{f_(s['hi'])}) | "
                 f"{f_(s['med'])} | {f_(s['h1'])} / {f_(s['h2'])} | {f_(s['stress'])} | {f_(s['debit'], '{:,.0f}')} |")
    p = t[t.run == "primary"] if len(t) else t
    if len(p):
        L += ["", "Primary by year:", "", "```", p.groupby("year").net.agg(["count", "mean", "sum"]).round(0).to_string(),
              "```", "", "Primary exit reasons:", "", "```", p.groupby("why").net.agg(["count", "mean"]).round(0)
              .to_string(), "```", "", "Largest share of P&L: top 10 entry months:", "", "```",
              p.groupby("month").net.agg(["count", "sum"]).sort_values("sum", ascending=False).head(10).round(0)
              .to_string(), "```"]
    L += ["", "Dropped (pre-registered guards): " + ", ".join(f"{k[0]} {k[1]}: {v}" for k, v in sorted(drops.items())),
          "", f"**Verdict H033: {verdict(S['primary'], S['control'])}**", ""]
    return "\n".join(L)


def main():
    t, drops = run()
    RESULTS.mkdir(parents=True, exist_ok=True)
    t.to_csv(RESULTS / "H033_trades.csv.gz", index=False)
    md = report(t, drops)
    (RESULTS / "H033.md").write_text(md + "\n")
    print(md)


if __name__ == "__main__":
    main()
