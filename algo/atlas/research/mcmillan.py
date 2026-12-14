"""H029-H032 - four strategies from McMillan, "Options as a Strategic Investment", on REAL exchange EOD prices.
Pre-registration (fixed before any result): results/atlas_v2/H029_H032_prereg.md.
  H029 long ATM straddle when IV is cheap (VIX percentile <= 20 and ATM IV < HV20)
  H030 equity put-call ratio contrarian -> index future, 20 sessions
  H031 call ratio spread (1 x 0.50 delta long, 2 x 0.25 delta short), action-point stop
  H032 covered call (long future + short 0.25 delta call, monthly, to expiry)
Decisions on day d's close, fills at the next session's close. Never modelled option prices.
  python -m algo.atlas.research.mcmillan -> results/atlas_v2/H029.md ... H032.md, H029_H032_trades.csv.gz"""
from __future__ import annotations

import math
from datetime import date

import numpy as np
import pandas as pd

from .. import costs as C
from ..config import RESULTS, load
from ..options import pricing as P
from .stockopt_vs_cash import lot_of

INDICES = ("NIFTY", "BANKNIFTY", "SENSEX")
EXCH = {"NIFTY": "NSE", "BANKNIFTY": "NSE", "SENSEX": "BSE"}
START = {"NIFTY": "2019-01-01", "BANKNIFTY": "2019-01-01", "SENSEX": "2024-01-01"}
FUT_INDICES = ("NIFTY", "BANKNIFTY")
FUT_SLIP = 0.0001
SPLIT = 2023
SEED = 29
MARGIN = 150_000.0
H029 = dict(ivp_max=20, dte=(30, 50), dte_uncond=45, target=1.5, time_dte=10)
H030 = dict(ma=21, look=252, hi=90, lo=10, recent=10, turn=3, hold=20)
H031 = dict(dte=(25, 45), dte_tgt=35, long_d=0.50, short_d=0.25, tp=0.5)
H032 = dict(dte=(25, 45), dte_tgt=30, call_d=0.25)


def months():
    return [f"{y}-{m:02d}" for y in range(2019, 2027) for m in range(1, 13)]


def slip(p, m=1.0):
    return max(0.5, 0.01 * p) * m


# ---------------- data ----------------
def load_all(month_fn=None, spots=None, indices=INDICES) -> dict:
    """One pass over the EOD months: per index the option rows (<= 50 DTE, +-15% of the close), the index futures and
    the index-option put-call totals; plus the NSE stock-option put-call totals."""
    from .h018 import month_nocache
    from .regime import daily_close
    month_fn = month_fn or month_nocache
    spots = spots or {ix: daily_close(ix) for ix in indices}
    sp = {ix: {str(k): float(v) for k, v in s.items()} for ix, s in spots.items()}
    opt, fut, ipcr, epcr = *({ix: [] for ix in indices} for _ in range(3)), []
    for ym in months():
        m = month_fn(ym)
        if m is None or not len(m):
            continue
        o = m[m["type"].isin(["CE", "PE"])]
        if "instrument" in o:
            st = o[(o["instrument"] == "OPTSTK") & (o["exch"] == "NSE")]
            epcr.append(st.groupby(["day", "type"])["contracts"].sum())
        for ix in indices:
            x = o[(o["symbol"] == ix) & (o["exch"] == EXCH[ix])]
            if not len(x):
                continue
            ipcr[ix].append(x.groupby(["day", "type"])["contracts"].sum())
            ex = pd.Series(x["expiry"].unique(), dtype=object)  # every listed expiry, BEFORE the 50-DTE cut
            mon = {max(g) for _, g in ex.groupby(ex.str[:7])}
            s = x["day"].map(sp[ix])
            dte = (pd.to_datetime(x["expiry"]) - pd.to_datetime(x["day"])).dt.days
            x = x[s.notna() & (dte >= 0) & (dte <= 50) & ((x["strike"] / s - 1).abs() <= 0.15)]
            x = x[x["expiry"].isin(mon)]                   # all four option studies use monthly expiries only
            opt[ix].append(x[["day", "expiry", "strike", "type", "close", "settle", "contracts", "value", "lot"]])
            f = m[(m["type"] == "FUT") & (m["symbol"] == ix) & (m["exch"] == EXCH[ix])]
            if "instrument" in f:
                f = f[f["instrument"] == "FUTIDX"]
            fut[ix].append(f[["day", "expiry", "close", "settle", "contracts", "value", "lot"]])

    def cat(L):
        return pd.concat(L, ignore_index=True) if L else pd.DataFrame()

    def ratio(L):
        if not L:
            return pd.Series(dtype=float)
        a = pd.concat(L).groupby(level=[0, 1]).sum().unstack()
        return (a.get("PE") / a.get("CE")).replace([np.inf, -np.inf], np.nan).dropna().sort_index()
    return dict(spot=spots, opt={ix: cat(v) for ix, v in opt.items()}, fut={ix: cat(v) for ix, v in fut.items()},
                ipcr={ix: ratio(v) for ix, v in ipcr.items()}, epcr=ratio(epcr))


class Chain:
    """Real EOD option marks for one index."""

    def __init__(self, df: pd.DataFrame, rate: float):
        self.r = rate
        self.q = {(r.day, r.expiry, float(r.strike), r.type): r for r in df.itertuples(index=False)}
        self.strikes = {}
        for (d, e, k, ty) in self.q:
            self.strikes.setdefault((d, e, ty), []).append(k)
        self.exps = sorted(df["expiry"].unique()) if len(df) else []
        s = pd.Series(self.exps, dtype=object)
        self.monthly = sorted({max(g) for _, g in s.groupby(s.str[:7])}) if len(s) else []

    def row(self, d, e, k, ty):
        return self.q.get((d, e, float(k), ty))

    @staticmethod
    def traded(r) -> bool:
        return r is not None and (r.contracts or 0) > 0 and r.close > 0

    def mark(self, d, e, k, ty):
        r = self.row(d, e, k, ty)
        if r is None:
            return None
        if self.traded(r):
            return float(r.close)
        return float(r.settle) if pd.notna(r.settle) and r.settle > 0 else None

    def iv(self, d, e, k, ty, S):
        r = self.row(d, e, k, ty)
        if not self.traded(r):
            return None
        T = P.t_years(pd.Timestamp(f"{d} 15:30"), pd.Timestamp(f"{e} 15:30"))
        return P.implied_vol(float(r.close), S, float(k), T, self.r, 1 if ty == "CE" else -1)

    def delta_pick(self, d, e, S, ty, target):
        T = P.t_years(pd.Timestamp(f"{d} 15:30"), pd.Timestamp(f"{e} 15:30"))
        best = None
        for k in self.strikes.get((d, e, ty), []):
            v = self.iv(d, e, k, ty, S)
            if v is None:
                continue
            d1 = (math.log(S / k) + (self.r + v * v / 2) * T) / (v * math.sqrt(T))
            dl = abs(P.norm.cdf(d1) - (0 if ty == "CE" else 1))
            if best is None or abs(dl - target) < best[0]:
                best = (abs(dl - target), k)
        return best[1] if best else None

    def atm(self, d, e, S):
        ks = sorted(set(self.strikes.get((d, e, "CE"), [])) & set(self.strikes.get((d, e, "PE"), [])),
                    key=lambda k: abs(k - S))
        for k in ks:
            if self.traded(self.row(d, e, k, "CE")) and self.traded(self.row(d, e, k, "PE")):
                return k
        return None

    def lot(self, d, e, k, ty):
        r = self.row(d, e, k, ty)
        if r is None:
            return float("nan")
        return lot_of(dict(r._asdict()))[0]


def _days(spot: pd.Series, ix: str, last: str | None) -> list[str]:
    d = [str(x) for x in spot.index if str(x) >= START[ix]]
    return [x for x in d if last is None or x <= last]


def entry_day(days, exp, lo, hi, tgt):
    """Decision session with days-to-expiry closest to tgt inside [lo, hi]."""
    ed = date.fromisoformat(exp)
    c = [(abs((ed - date.fromisoformat(d)).days - tgt), d) for d in days
         if lo <= (ed - date.fromisoformat(d)).days <= hi]
    return min(c)[1] if c else None


# ---------------- generic option trade on daily closes ----------------
def option_trade(ch: Chain, legs, exp, fill, days, spot: dict, exch, exit_fn=None):
    """legs [(K, ty, q)] (q > 0 bought). Filled at `fill`'s close. Each later close: exit_fn(u, value, S, info) -> reason
    or None; the exit fills at the NEXT session's close (expiry: intrinsic). -> dict or None."""
    p0 = [ch.mark(fill, exp, k, ty) for k, ty, _ in legs]
    if any(p is None for p in p0):
        return None
    v0 = sum(q * p for p, (_, _, q) in zip(p0, legs))
    path = [u for u in days if fill < u <= exp]
    last, xs, why, xday, settle = list(p0), None, None, None, False
    pre = [u for u in days if u < exp]
    last_pre = pre[-1] if pre else None
    for j, u in enumerate(path):
        S = spot.get(u)
        if u == exp:
            if S is None:
                return None
            xs, xday, settle = [max(0.0, (S - k) if ty == "CE" else (k - S)) for k, ty, _ in legs], u, True
            why = why or "expiry"
            break
        px = [ch.mark(u, exp, k, ty) for k, ty, _ in legs]
        px = [p if p is not None else l_ for p, l_ in zip(px, last)]
        last = px
        if why is not None:                          # decided yesterday: fill at today's close
            xs, xday = px, u
            break
        v = sum(q * p for p, (_, _, q) in zip(px, legs))
        nxt = path[j + 1] if j + 1 < len(path) else None
        why = exit_fn(u, v, S, dict(v0=v0, nxt=nxt, last_pre=last_pre, exp=exp)) if exit_fn else None
    if xs is None:
        return None

    def cost(m, cm, lot):
        """-> (gross Rs, charges Rs). Charges on RUPEE values: the flat brokerage per order is not per unit."""
        g = ch_ = 0.0
        for p, x, (_, _, q) in zip(p0, xs, legs):
            n = abs(q)
            e = p + slip(p, m) if q > 0 else p - slip(p, m)
            xf = x if settle else (max(x - slip(x, m), 0.0) if q > 0 else x + slip(x, m))
            g += q * (xf - e) * lot
            bv, sv = (e * n * lot, xf * n * lot) if q > 0 else (xf * n * lot, e * n * lot)
            ch_ += C.charges("options", bv, sv, 2 * n, exch) * cm
        return g, ch_
    return dict(p0=p0, xs=xs, v0=v0, exit_day=xday, why=why, settle=settle, cost=cost)


def priced(tr, lot, exch=None) -> dict:
    g, ch = tr["cost"](1.0, 1.0, lot)
    gs, chs = tr["cost"](2.0, 1.5, lot)
    xv = sum(q * x for x, (_, _, q) in zip(tr["xs"], tr["legs"])) if "legs" in tr else np.nan
    return dict(net=g - ch, net_stress=gs - chs, mid_gross=(xv - tr["v0"]) * lot, charges=ch)


# ---------------- H029 straddle buying ----------------
def h029(ix, ch: Chain, spot: pd.Series, ivp: dict, days) -> pd.DataFrame:
    s = {str(k): float(v) for k, v in spot.items()}
    lr = np.log(spot.astype(float)).diff()
    hv = {str(k): float(v) for k, v in (lr.rolling(20).std() * np.sqrt(252)).items()}
    lo, hi = H029["dte"]
    rows = []

    def ex(u, v, S, info):
        if v >= H029["target"] * info["v0"]:
            return "target"
        if (date.fromisoformat(info["exp"]) - date.fromisoformat(u)).days <= H029["time_dte"]:
            return "time"
        return None

    def trade(run, d, exp, info):
        k = ch.atm(d, exp, s[d])
        if k is None:
            return None
        i = days.index(d)
        if i + 1 >= len(days):
            return None
        legs = [(k, "CE", 1), (k, "PE", 1)]
        tr = option_trade(ch, legs, exp, days[i + 1], days, s, EXCH[ix], ex)
        if tr is None:
            return None
        lot = ch.lot(d, exp, k, "CE")
        if not np.isfinite(lot):
            return None
        tr["legs"] = legs
        rows.append(dict(study="H029", run=run, ix=ix, side=0, entry=days[i + 1], exit_day=tr["exit_day"],
                         year=int(d[:4]), exp=exp, legs=f"+CE{k:g};+PE{k:g}", why=tr["why"], lot=lot,
                         debit=tr["v0"] * lot, **info, **priced(tr, lot)))
        return tr["exit_day"]
    busy = ""
    for d in days:                                         # PRIMARY: daily scan, one position at a time
        if d <= busy or d not in s:
            continue
        cands = [e for e in ch.monthly if lo <= (date.fromisoformat(e) - date.fromisoformat(d)).days <= hi]
        if not cands or not (ivp.get(d, np.nan) <= H029["ivp_max"]):
            continue
        exp = cands[0]
        k = ch.atm(d, exp, s[d])
        if k is None:
            continue
        ivs = [ch.iv(d, exp, k, t, s[d]) for t in ("CE", "PE")]
        if any(v is None for v in ivs) or not np.isfinite(hv.get(d, np.nan)):
            continue
        atm_iv = float(np.mean(ivs))
        if atm_iv < hv[d]:
            x = trade("primary", d, exp, dict(ivp=ivp.get(d), atm_iv=atm_iv, hv20=hv[d]))
            busy = x or busy
    for exp in ch.monthly:                                 # SECONDARY: every month, unconditional
        d = entry_day(days, exp, lo, hi, H029["dte_uncond"])
        if d:
            trade("unconditional", d, exp, dict(ivp=ivp.get(d), atm_iv=np.nan, hv20=hv.get(d)))
    return pd.DataFrame(rows)


# ---------------- H030 put-call ratio -> index future ----------------
def pcr_signals(r: pd.Series) -> pd.Series:
    """+1 BUY / -1 SELL / 0 per session (decision at that close)."""
    ma = r.rolling(H030["ma"]).mean()
    p = ma.rolling(H030["look"], min_periods=H030["look"]).apply(lambda a: 100 * (a[:-1] < a[-1]).mean(), raw=True)
    hi = (p >= H030["hi"]).astype(float).rolling(H030["recent"]).max() > 0
    lo = (p <= H030["lo"]).astype(float).rolling(H030["recent"]).max() > 0
    down, up = ma < ma.shift(H030["turn"]), ma > ma.shift(H030["turn"])
    return pd.Series(np.where(hi & down, 1, np.where(lo & up, -1, 0)), index=r.index)


class Futures:
    def __init__(self, df: pd.DataFrame, days):
        self.q = {(r.day, r.expiry): r for r in df.itertuples(index=False)} if len(df) else {}
        self.exps = sorted(df["expiry"].unique()) if len(df) else []
        self.days = days
        self.prev = {}
        for e in self.exps:
            pr = [d for d in days if d < e]
            self.prev[e] = pr[-1] if pr else None

    def px(self, d, e):
        r = self.q.get((d, e))
        if r is None:
            return None
        if (r.contracts or 0) > 0 and r.close > 0:
            return float(r.close)
        return float(r.settle) if pd.notna(r.settle) and r.settle > 0 else None

    def lot(self, d, e):
        r = self.q.get((d, e))
        if r is None:
            return float("nan")
        if pd.notna(r.lot) and r.lot > 0:
            return float(r.lot)
        if (r.contracts or 0) > 0 and r.value > 0 and r.close > 0:
            return float(round(r.value / (r.contracts * r.close)))
        return float("nan")

    def front(self, d):
        for e in self.exps:
            if e > d and self.prev.get(e) and self.prev[e] > d:
                return e
        return None


def fut_trade(F: Futures, side, fill, hold, exch="NSE", slip_=FUT_SLIP):
    """Long / short 1 lot from `fill`'s close for `hold` sessions, rolled at the close before each expiry."""
    days = F.days
    if fill not in days:
        return None
    i = days.index(fill)
    if i + hold >= len(days):
        return None
    out_day = days[i + hold]
    e = F.front(fill)
    if e is None:
        return None
    lot = F.lot(fill, e)
    p_in = F.px(fill, e)
    if p_in is None or not np.isfinite(lot):
        return None
    legs, u = [], fill
    while True:
        roll = F.prev.get(e)
        end = out_day if roll is None or roll >= out_day else roll
        p_out = F.px(end, e)
        if p_out is None:
            return None
        legs.append((p_in, p_out))
        if end == out_day:
            break
        e2 = F.front(end)
        if e2 is None:
            return None
        p_in, e, u = F.px(end, e2), e2, end
        if p_in is None:
            return None

    def net(m=1.0, cm=1.0):
        g = ch = 0.0
        for a, b in legs:
            ea, xb = a * (1 + side * slip_ * m), b * (1 - side * slip_ * m)
            g += side * (xb - ea) * lot
            bv, sv = (ea * lot, xb * lot) if side > 0 else (xb * lot, ea * lot)
            ch += C.charges("futures", bv, sv, 2, exch) * cm
        return g - ch, g
    n, g = net()
    return dict(net=n, net_stress=net(5.0, 1.5)[0], mid_gross=side * sum(b - a for a, b in legs) * lot,
                exit_day=out_day, lot=lot, rolls=len(legs) - 1)


def h030(ix, F: Futures, sig: pd.Series, run: str) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    days = F.days
    pos = {d: i for i, d in enumerate(days)}
    rows, busy = [], ""
    sig = sig[[d for d in sig.index if d in pos]]
    for d, v in sig.items():
        if v == 0 or d <= busy:
            continue
        i = pos[d]
        if i + 1 >= len(days):
            continue
        t = fut_trade(F, int(v), days[i + 1], H030["hold"])
        if t is None:
            continue
        busy = t["exit_day"]
        yr = [x for x in days if x[:4] == d[:4] and pos[x] + H030["hold"] < len(days)]
        ctl = None
        for _ in range(20):
            c = fut_trade(F, int(v), yr[int(rng.integers(0, len(yr)))], H030["hold"]) if yr else None
            if c is not None:
                ctl = c["net"]
                break
        rows.append(dict(study="H030", run=run, ix=ix, side=int(v), entry=days[i + 1], year=int(d[:4]), why="hold",
                         legs="FUT", ctl=ctl, **t))
    return pd.DataFrame(rows)


# ---------------- H031 ratio spread ----------------
def h031(ix, ch: Chain, spot: pd.Series, days) -> pd.DataFrame:
    s = {str(k): float(v) for k, v in spot.items()}
    rows = []
    for run, ty in (("primary_call", "CE"), ("secondary_put", "PE")):
        for exp in ch.monthly:
            d = entry_day(days, exp, *H031["dte"], H031["dte_tgt"])
            if d is None or d not in s:
                continue
            i = days.index(d)
            if i + 1 >= len(days):
                continue
            kl = ch.delta_pick(d, exp, s[d], ty, H031["long_d"])
            ks = ch.delta_pick(d, exp, s[d], ty, H031["short_d"])
            if kl is None or ks is None or kl == ks:
                continue
            legs = [(kl, ty, 1), (ks, ty, -2)]
            f = days[i + 1]
            p = [ch.mark(f, exp, k, t) for k, t, _ in legs]
            if any(x is None for x in p):
                continue
            credit = -(p[0] - 2 * p[1])
            w = abs(ks - kl)
            B = ks + w + credit if ty == "CE" else ks - w - credit
            mx = w + credit

            def ex(u, v, S, info, B=B, mx=mx, ty=ty):
                if (S >= B) if ty == "CE" else (S <= B):
                    return "stop"
                if v - info["v0"] >= H031["tp"] * mx:
                    return "target"
                if info["nxt"] is not None and info["nxt"] == info["last_pre"]:
                    return "time"
                return None
            tr = option_trade(ch, legs, exp, f, days, s, EXCH[ix], ex)
            lot = ch.lot(d, exp, kl, ty)
            if tr is None or not np.isfinite(lot):
                continue
            tr["legs"] = legs
            pz = priced(tr, lot)
            rows.append(dict(study="H031", run=run, ix=ix, side=0, entry=f, exit_day=tr["exit_day"], year=int(d[:4]),
                             exp=exp, legs=f"+1{ty}{kl:g};-2{ty}{ks:g}", why=tr["why"], lot=lot,
                             debit=-credit * lot, breakeven=B, ror=pz["net"] / MARGIN, **pz))
    return pd.DataFrame(rows)


# ---------------- H032 covered call ----------------
def h032(ix, ch: Chain, spot: pd.Series, F: Futures | None, days) -> pd.DataFrame:
    s = {str(k): float(v) for k, v in spot.items()}
    rows = []
    for exp in ch.monthly:
        d = entry_day(days, exp, *H032["dte"], H032["dte_tgt"])
        if d is None or d not in s or exp not in s:
            continue
        i = days.index(d)
        if i + 1 >= len(days):
            continue
        f = days[i + 1]
        k = ch.delta_pick(d, exp, s[d], "CE", H032["call_d"])
        if k is None:
            continue
        legs = [(k, "CE", -1)]
        tr = option_trade(ch, legs, exp, f, days, s, EXCH[ix], None)
        lot = ch.lot(d, exp, k, "CE")
        if tr is None or not np.isfinite(lot):
            continue
        tr["legs"] = legs
        call = priced(tr, lot)
        if F is not None:
            p_in = F.px(f, exp)
            if p_in is None:
                continue
        else:
            p_in = s[f]
        p_out = s[exp]                                     # the future settles at the final index close
        e = p_in * (1 + FUT_SLIP)
        fut_g = (p_out - e) * lot
        fut_n = fut_g - C.charges("futures", e * lot, p_out * lot, 2, EXCH[ix])
        rows.append(dict(study="H032", run="primary", ix=ix, side=1, entry=f, exit_day=exp, year=int(d[:4]), exp=exp,
                         legs=f"-CE{k:g}+FUT", why="expiry", lot=lot, debit=-tr["p0"][0] * lot,
                         long_net=fut_n, covered_net=fut_n + call["net"], **call))
    return pd.DataFrame(rows)


# ---------------- metrics + report ----------------
def boot(x, n=5000, seed=SEED):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 2:
        return (np.nan,) * 3
    m = x[np.random.default_rng(seed).integers(0, len(x), (n, len(x)))].mean(1)
    return tuple(np.percentile(m, [5, 50, 95]))


def stats(g: pd.DataFrame, sessions, col="net") -> dict:
    if g is None or not len(g):
        return dict(n=0)
    g = g.sort_values("exit_day")
    x = g[col].to_numpy(float)
    eq = np.cumsum(x)
    w, l_ = x[x > 0].sum(), -x[x < 0].sum()
    dd = g.groupby("exit_day")[col].sum().reindex(sorted(set(sessions)), fill_value=0.0).to_numpy(float)
    sd = dd.std(ddof=1) if len(dd) > 1 else np.nan
    b = boot(x)
    h1, h2 = x[(g.year < SPLIT).to_numpy()], x[(g.year >= SPLIT).to_numpy()]
    st = g["net_stress"].to_numpy(float) if "net_stress" in g and col == "net" else x
    return dict(n=len(x), total=x.sum(), mean=x.mean(), lo=b[0], hi=b[2], win=100 * (x > 0).mean(),
                pf=w / l_ if l_ > 0 else np.inf, dd=float(np.max(np.maximum.accumulate(np.r_[0, eq])[1:] - eq)),
                sharpe=dd.mean() / sd * np.sqrt(252) if sd and sd > 0 else np.nan,
                h1=h1.mean() if len(h1) else np.nan, h2=h2.mean() if len(h2) else np.nan, stress=np.nanmean(st))


def f_(v, fmt="{:+,.0f}"):
    return "-" if v is None or (isinstance(v, float) and not np.isfinite(v)) else fmt.format(v)


HDR = ["| Run | Index | n | Net PnL | Win % | PF | Max DD | Sharpe | Rs/trade (5..95% CI) | before / from 2023 | "
       "stress |", "|---|---|---|---|---|---|---|---|---|---|---|"]


def row(run, ix, s) -> str:
    if not s.get("n"):
        return f"| {run} | {ix} | 0 | - | - | - | - | - | - | - | - |"
    return (f"| {run} | {ix} | {s['n']} | {f_(s['total'])} | {s['win']:.0f}% | {f_(s['pf'], '{:.2f}')} | "
            f"{f_(s['dd'], '{:,.0f}')} | {f_(s['sharpe'], '{:+.2f}')} | {f_(s['mean'])} ({f_(s['lo'])}..{f_(s['hi'])}) | "
            f"{f_(s['h1'])} / {f_(s['h2'])} | {f_(s['stress'])} |")


def verdict(pooled, per, extra_ok=True, extra_txt="") -> str:
    if pooled.get("n", 0) < 30:
        return f"INCONCLUSIVE (n = {pooled.get('n', 0)} < 30)"
    ok = (pooled["lo"] > 0 and pooled["h1"] > 0 and pooled["h2"] > 0 and pooled["stress"] > 0
          and all(s["mean"] > 0 for s in per.values() if s.get("n", 0) >= 30) and extra_ok)
    return ("PASS (forward-paper candidate only)" if ok else "FAIL -> KILL") + (f" [{extra_txt}]" if extra_txt else "")


def table(t, runs, sessions, col="net"):
    L, out = list(HDR), {}
    for run in runs:
        g = t[t.run == run] if len(t) else t
        ixs = sorted(g.ix.unique()) if len(g) else []
        allsess = sorted(set().union(*(set(sessions[i]) for i in ixs))) if ixs else []
        for i in ixs:
            s = stats(g[g.ix == i], sessions[i], col)
            out[(run, i)] = s
            L.append(row(run, i, s))
        s = stats(g, allsess, col)
        out[(run, "ALL")] = s
        L.append(row(f"**{run}**", "**pooled**", s))
    return L, out


def per_ix(out, run):
    return {k[1]: v for k, v in out.items() if k[0] == run and k[1] != "ALL"}


HEAD = ("Pre-registered 15 Dec 2026 (results/atlas_v2/H029_H032_prereg.md). REAL exchange EOD prices; decision at "
        "day d's close, fill at the next close; full charges; options slippage max(Rs 0.5, 1%) per leg per side, "
        "futures 0.01%; stress = slippage x2 (futures x5), charges x1.5. 1 lot of the era.")


def report_h029(t, sessions) -> str:
    L, out = table(t, ["primary", "unconditional"], sessions)
    p, u = out.get(("primary", "ALL"), {}), out.get(("unconditional", "ALL"), {})
    beat = p.get("n", 0) and u.get("n", 0) and p["mean"] > u["mean"]
    v = verdict(p, per_ix(out, "primary"), bool(beat), f"primary mean {f_(p.get('mean'))} vs unconditional "
                f"{f_(u.get('mean'))}")
    ex = t.groupby(["run", "why"]).size().unstack(fill_value=0).to_string() if len(t) else ""
    return "\n".join(["# H029 - long ATM straddle when implied volatility is cheap (McMillan)", "", HEAD, "",
                      "PRIMARY: VIX percentile <= 20 AND ATM IV < HV20, monthly expiry 30-50 DTE, exit at 1.5x the "
                      "debit or 10 DTE. UNCONDITIONAL: the same straddle every month at ~45 DTE.", "", *L, "",
                      "Exit reasons:", "", "```", ex, "```", "", f"**Verdict H029: {v}**", ""])


def report_h030(t, sessions) -> str:
    L, out = table(t, ["equity_pcr", "index_pcr"], sessions)
    lines = []
    for run in ("equity_pcr", "index_pcr"):
        g = t[(t.run == run)].dropna(subset=["ctl"]) if len(t) else t
        d = (g["net"] - g["ctl"]).to_numpy(float) if len(g) else np.array([])
        b = boot(d)
        lines.append(f"- {run}: paired trade - random control (n = {len(d)}): {f_(np.mean(d) if len(d) else np.nan)} "
                     f"({f_(b[0])}..{f_(b[2])})")
        if run == "equity_pcr":
            plo = b[0]
    sides = t.groupby(["run", "side"]).net.agg(["count", "mean"]).to_string() if len(t) else ""
    v = verdict(out.get(("equity_pcr", "ALL"), {}), per_ix(out, "equity_pcr"),
                bool(np.isfinite(plo) and plo > 0), "paired vs control CI lo " + f_(plo))
    return "\n".join(["# H030 - put-call ratio contrarian -> index future (McMillan)", "", HEAD, "",
                      "PRIMARY (equity_pcr): NSE stock-option put/call contracts, 21-session MA at a 252-session "
                      "extreme (>= 90th / <= 10th percentile in the last 10 sessions) that has turned (vs 3 sessions "
                      "ago) -> long / short 1 lot near-month future for 20 sessions. SECONDARY index_pcr: each index's "
                      "own options.", "", *L, "", *lines, "", "By side:", "", "```", sides, "```", "",
                      f"**Verdict H030: {v}**", ""])


def report_h031(t, sessions) -> str:
    L, out = table(t, ["primary_call", "secondary_put"], sessions)
    ex = t.groupby(["run", "why"]).size().unstack(fill_value=0).to_string() if len(t) else ""
    ror = t.groupby("run").ror.mean().to_string() if len(t) else ""
    v = verdict(out.get(("primary_call", "ALL"), {}), per_ix(out, "primary_call"))
    return "\n".join(["# H031 - call ratio spread, 1 x 0.50 delta long / 2 x 0.25 delta short (McMillan)", "", HEAD,
                      "", "Monthly expiry, decided at ~35 DTE. Stop: index close beyond the expiry break-even; target: "
                      "50% of max profit; else the session before expiry. Naked short leg: assumed margin Rs 1.5 lakh.",
                      "", *L, "", "Mean return on Rs 1.5 lakh margin per trade:", "", "```", ror, "```", "",
                      "Exit reasons:", "", "```", ex, "```", "", f"**Verdict H031: {v}**", ""])


def report_h032(t, sessions) -> str:
    L, out = table(t, ["primary"], sessions)
    comp = []
    for i in sorted(t.ix.unique()) if len(t) else []:
        g = t[t.ix == i]
        a = stats(g, sessions[i], "covered_net")
        b = stats(g, sessions[i], "long_net")
        comp.append(f"| {i} | {a['n']} | {f_(a['total'])} | {f_(b['total'])} | {f_(a['sharpe'], '{:+.2f}')} | "
                    f"{f_(b['sharpe'], '{:+.2f}')} | {f_(a['dd'], '{:,.0f}')} | {f_(b['dd'], '{:,.0f}')} |")
    v = verdict(out.get(("primary", "ALL"), {}), per_ix(out, "primary"))
    return "\n".join(["# H032 - covered call writing on the index (McMillan buy-write)", "", HEAD, "",
                      "Long 1 lot future + short 1 lot ~0.25 delta call, same monthly expiry, decided at ~30 DTE, held "
                      "to expiry. The table is the SHORT CALL leg = covered minus plain long (the value writing adds).",
                      "", *L, "", "Covered vs plain long (per index):", "",
                      "| Index | cycles | covered total | long total | covered Sharpe | long Sharpe | covered max DD | "
                      "long max DD |", "|---|---|---|---|---|---|---|---|", *comp, "", f"**Verdict H032: {v}**", ""])


def main():
    from .regime import table as rtable
    data = load_all()
    rate = load("kite")["risk_free"]
    ivp = {str(k): float(v) for k, v in rtable()["ivp"].items()}
    parts, sessions = {k: [] for k in ("H029", "H030", "H031", "H032")}, {}
    for ix in INDICES:
        spot, odf = data["spot"][ix], data["opt"][ix]
        if not len(odf):
            continue
        ch = Chain(odf, rate)
        days = _days(spot, ix, odf["day"].max())
        sessions[ix] = days
        F = Futures(data["fut"][ix], days) if ix in FUT_INDICES and len(data["fut"][ix]) else None
        parts["H029"].append(h029(ix, ch, spot, ivp, days))
        print(ix, "H029 done", flush=True)
        if F is not None:
            parts["H030"].append(h030(ix, F, pcr_signals(data["epcr"]), "equity_pcr"))
            parts["H030"].append(h030(ix, F, pcr_signals(data["ipcr"][ix]), "index_pcr"))
            print(ix, "H030 done", flush=True)
        parts["H031"].append(h031(ix, ch, spot, days))
        parts["H032"].append(h032(ix, ch, spot, F, days))
        print(ix, "H031/H032 done", flush=True)
        del ch
        data["opt"][ix] = None
    RESULTS.mkdir(parents=True, exist_ok=True)
    allt = []
    for k, fn in (("H029", report_h029), ("H030", report_h030), ("H031", report_h031), ("H032", report_h032)):
        t = pd.concat([x for x in parts[k] if len(x)], ignore_index=True) if any(len(x) for x in parts[k]) else \
            pd.DataFrame(columns=["run", "ix", "net", "net_stress", "exit_day", "year", "why", "side", "ctl", "ror"])
        md = fn(t, sessions)
        (RESULTS / f"{k}.md").write_text(md + "\n")
        print(md, flush=True)
        allt.append(t)
    pd.concat(allt, ignore_index=True).to_csv(RESULTS / "H029_H032_trades.csv.gz", index=False)


if __name__ == "__main__":
    main()
