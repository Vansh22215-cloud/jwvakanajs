"""H018a / H018b / H018c - rule-based SMC market structure (pre-registration: results/atlas_v2/H018_smc_structure_prereg.md).
Runs on Actions: index candles are decrypted from git, stock 5m history comes from the encrypted Release backup,
option prices are SEMI-SYNTHETIC (H014 engine).
  python -m algo.atlas.research.h018 -> results/atlas_v2/H018abc.md (+ H018abc_trades.csv.gz)
Research only: no live signals, no orders."""
from __future__ import annotations

import math
from datetime import time

import numpy as np
import pandas as pd

from ...live import cap_price
from .. import costs as C
from ..config import RESULTS, load
from ..features import smc_structure as S
from . import trend_options as T

LOCK = pd.Timestamp("2026-07-01")                 # lockbox starts (read after the development verdict)
HALF = 2023
W_A, W_B, ZONE, STOP_PAD, R_TGT, MAX_RISK = 12, 26, 0.5, 0.1, 2.0, 0.015
LAST_SIG, EXIT_AT = time(14, 15), time(15, 15)
RISK_RS, NOTIONAL, SLIP = 1_264.0, 25_271.35 * 2.5 / 3, 0.0003   # = H012 / mgmt_ab sizing for cash MIS
LOT = {"NIFTY": 65, "BANKNIFTY": 30, "SENSEX": 20}
BASE = S.Params()
SENS = {"N=2": S.Params(n=2), "N=4": S.Params(n=4), "k=0.8": S.Params(k_atr=0.8), "k=1.2": S.Params(k_atr=1.2)}
BULLISH = {"BOS_BULL": 1, "CHOCH_BULL": 1, "BOS_BEAR": -1, "CHOCH_BEAR": -1}


# ---------------- setups ----------------
def _arr(df):
    return (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))


def _events(st) -> list:
    """Event per bar as str or None (pandas stores missing events as NaN)."""
    return [e if isinstance(e, str) else None for e in st.event.to_numpy()]


def signals_a(df: pd.DataFrame, st: pd.DataFrame, window=W_A, last=LAST_SIG) -> list[dict]:
    """H018a BOS + pullback: arm on BOS, zone = [HL, midpoint of HL..broken level], trigger = bar that dips into
    the zone, closes in trend direction and stays beyond the invalidation level."""
    o, h, l, c = _arr(df)
    tod = df.index.time
    ev, ts = _events(st), st.trend_state.to_numpy()
    inv, brk, atr = (st[x].to_numpy(float) for x in ("invalidation_level", "broken_level", "atr"))
    out, arm = [], None
    for i in range(len(c)):
        e = ev[i]
        if e in ("BOS_BULL", "BOS_BEAR"):
            s = BULLISH[e]
            arm = dict(side=s, i0=i, mid=inv[i] + ZONE * (brk[i] - inv[i])) if np.isfinite(inv[i]) else None
            continue
        if e is not None:                                   # CHOCH: the trend this setup was armed for is over
            arm = None
            continue
        if arm is None:
            continue
        s = arm["side"]
        if i - arm["i0"] > window or ts[i] != ("BULL" if s > 0 else "BEAR") or not np.isfinite(inv[i]):
            arm = None
            continue
        touched = l[i] <= arm["mid"] if s > 0 else h[i] >= arm["mid"]
        reject = (c[i] > o[i] and c[i] > inv[i]) if s > 0 else (c[i] < o[i] and c[i] < inv[i])
        if touched and reject and tod[i] <= last:
            out.append(dict(i=i, side=s, stop=inv[i] - s * STOP_PAD * atr[i]))
            arm = None
    return out


def signals_b(df: pd.DataFrame, st: pd.DataFrame, window=W_B, last=LAST_SIG) -> list[dict]:
    """H018b CHOCH + pullback + confirmation: arm on CHOCH; trigger = first BOS the same way inside the window
    while the new state holds (a pullback through the swing would flip the state and disarm)."""
    tod = df.index.time
    ev, ts = _events(st), st.trend_state.to_numpy()
    inv, atr = st.invalidation_level.to_numpy(float), st.atr.to_numpy(float)
    out, arm = [], None
    for i in range(len(ev)):
        e = ev[i]
        if e in ("CHOCH_BULL", "CHOCH_BEAR"):
            arm = dict(side=BULLISH[e], i0=i)
            continue
        if arm is None:
            continue
        s = arm["side"]
        if i - arm["i0"] > window or ts[i] != ("BULL" if s > 0 else "BEAR"):
            arm = None
            continue
        if e is not None and BULLISH[e] == s:
            if tod[i] <= last and np.isfinite(inv[i]):
                out.append(dict(i=i, side=s, stop=inv[i] - s * STOP_PAD * atr[i]))
            arm = None
    return out


# ---------------- simulation (signal timeframe) ----------------
_PREP = {}


def _prep(df, st):
    k = (id(df), id(st))
    if k not in _PREP:
        if len(_PREP) > 8:
            _PREP.clear()
        o, h, l, c = _arr(df)
        evd = np.array([BULLISH.get(e, 0) if e else 0 for e in _events(st)])
        _PREP[k] = (o, h, l, c, df.index.normalize(), df.index.time, evd, df, st)
    return _PREP[k]


def one_trade(df, st, i_sig: int, side: int, stop: float, max_risk=MAX_RISK):
    """Entry next open; stop first, then 2R target, opposing structure event -> next open, 15:15 open, day end."""
    o, h, l, c, day, tod, evd, _, _ = _prep(df, st)
    n, e_i = len(c), i_sig + 1
    if e_i >= n or day[e_i] != day[i_sig] or tod[e_i] >= EXIT_AT:
        return None
    e = o[e_i]
    risk = side * (e - stop)
    if not (0 < risk <= max_risk * e):
        return None
    tgt = e + side * R_TGT * risk

    def done(x, px, why):
        return dict(i_sig=i_sig, i_out=x, t_sig=df.index[i_sig], t_in=df.index[e_i], t_out=df.index[x], side=side,
                    entry=e, stop=stop, target=tgt, risk=risk, exit=px, why=why, pts=side * (px - e),
                    R=side * (px - e) / risk)
    pend = False
    for x in range(e_i, n):
        if day[x] != day[e_i]:
            return done(x - 1, c[x - 1], "eod")
        if pend:
            return done(x, o[x], "opposite")
        if tod[x] >= EXIT_AT:
            return done(x, o[x], "time")
        if side > 0:
            if l[x] <= stop: return done(x, min(o[x], stop), "stop")
            if h[x] >= tgt: return done(x, max(o[x], tgt), "target")
        else:
            if h[x] >= stop: return done(x, max(o[x], stop), "stop")
            if l[x] <= tgt: return done(x, min(o[x], tgt), "target")
        if evd[x] == -side:
            pend = True
    return done(n - 1, c[n - 1], "eod")


def simulate(df, st, sigs: list[dict]) -> list[dict]:
    """One open trade per symbol: a signal while a trade is open is skipped."""
    out, free_from = [], -1
    for s in sigs:
        if s["i"] < free_from:
            continue
        t = one_trade(df, st, s["i"], s["side"], s["stop"])
        if t:
            out.append(t)
            free_from = t["i_out"]
    return out


def control(df, st, trades: list[dict]) -> np.ndarray:
    """Random-direction control, exact expectation: mean of the long and the short trade from the same signal bar
    with the same risk distance and the same exit rules. Returns points per trade (nan if neither side fits)."""
    v = []
    for t in trades:
        legs = []
        for s in (1, -1):
            e = df["open"].iloc[t["i_sig"] + 1]
            x = one_trade(df, st, t["i_sig"], s, e - s * t["risk"])
            legs.append(x)
        v.append([lg for lg in legs])
    return v


# ---------------- pricing ----------------
def price_cash(t: dict, slip_mult=1.0, charge_mult=1.0) -> dict:
    qty = math.floor(min(RISK_RS / t["risk"], NOTIONAL / t["entry"]))
    if qty < 1:
        return dict(net=np.nan, gross=np.nan, cost=np.nan, qty=0)
    rt = C.round_trip("equity_intraday", t["entry"], t["exit"], qty, t["side"], "NSE", slip_mult=slip_mult)
    net = rt["gross"] - charge_mult * rt["charges"]
    return dict(net=net, gross=rt["gross"] + rt["slippage"], cost=charge_mult * rt["charges"] + rt["slippage"], qty=qty)


def price_fut(t: dict, ix: str, slip_mult=1.0, charge_mult=1.0) -> dict:
    rt = C.round_trip("futures", t["entry"], t["exit"], LOT[ix], t["side"], T.EXCH[ix], slip_mult=slip_mult)
    return dict(net=rt["gross"] - charge_mult * rt["charges"], gross=rt["gross"] + rt["slippage"],
                cost=charge_mult * rt["charges"] + rt["slippage"], qty=LOT[ix])


def priced(trades, fn, **kw) -> pd.DataFrame:
    return pd.DataFrame([{**t, **fn(t, **kw)} for t in trades])


def control_net(df, st, trades, fn, **kw) -> np.ndarray:
    """Per real trade: average net of the long and short control legs (legs that do not fit are dropped)."""
    out = []
    for legs in control(df, st, trades):
        nets = [fn(lg, **kw)["net"] for lg in legs if lg]
        nets = [x for x in nets if np.isfinite(x)]
        out.append(np.mean(nets) if nets else np.nan)
    return np.array(out, float)


# ---------------- index options (semi-synthetic) ----------------
def opt_trade(ix, m1day, t_entry, side, idx_stop, pr, exp, eod_row, strike, idx_tgt=None, opp_exit=None,
              stop_mode="touch", spread=T.SPREAD):
    """Mirror of trend_options.trade with an optional index target and a forced exit time.
    stop_mode 'close' = H014 rule (1-min close beyond the index stop); 'touch' = H018 rule (low/high touch)."""
    typ = "CE" if side > 0 else "PE"
    lot, _ = T.lot_of(eod_row._asdict() if hasattr(eod_row, "_asdict") else eod_row)
    day = pd.Timestamp(t_entry).normalize()
    path = m1day[(m1day.index >= t_entry) & (m1day.index <= day + pd.Timedelta(hours=15, minutes=14))]
    if path.empty or not lot or not np.isfinite(lot):
        return dict(skip="no path or lot")
    t0 = path.index[0]
    p0 = pr.price(exp, strike, typ, float(path["open"].iloc[0]), t0)
    if p0 is None:
        return dict(skip="IV not recoverable")
    entry = p0 * (1 + spread)
    cap_px = cap_price(entry, lot, T.CAP)
    exit_, why = None, "15:15"
    for t, b in path.iterrows():
        if opp_exit is not None and t >= opp_exit:
            exit_, why = pr.price(exp, strike, typ, float(b["open"]), t), "opposite"
            break
        adverse = b["low"] if side > 0 else b["high"]
        pa = pr.price(exp, strike, typ, float(adverse), t)
        if t > t0 and pa is not None and pa * (1 - spread) <= cap_px:
            exit_, why = cap_px / (1 - spread), "loss_cap"
            break
        if stop_mode == "close":
            hit = (b["close"] < idx_stop) if side > 0 else (b["close"] > idx_stop)
            spot = float(b["close"])
        else:
            hit = (b["low"] <= idx_stop) if side > 0 else (b["high"] >= idx_stop)
            spot = float(idx_stop) if not ((side > 0 and b["open"] < idx_stop) or (side < 0 and b["open"] > idx_stop)) \
                else float(b["open"])
        if hit:
            exit_, why = pr.price(exp, strike, typ, spot, t), "index_stop"
            break
        if idx_tgt is not None and ((side > 0 and b["high"] >= idx_tgt) or (side < 0 and b["low"] <= idx_tgt)):
            exit_, why = pr.price(exp, strike, typ, float(idx_tgt), t), "target"
            break
    if exit_ is None:
        exit_ = pr.price(exp, strike, typ, float(path["close"].iloc[-1]), path.index[-1])
    exit_ = (exit_ or 0.0) * (1 - spread)
    ch = C.charges("options", entry * lot, exit_ * lot, 2, T.EXCH[ix])
    return dict(contract=f"{ix} {exp} {strike:g}{typ}", lot=lot, opt_entry=entry, opt_exit=exit_, opt_why=why,
                net=(exit_ - entry) * lot - ch, cost=ch + 2 * spread * entry * lot,
                gross=(exit_ - entry) * lot + 2 * spread * entry * lot)


def month_nocache(ym: str) -> pd.DataFrame:
    """One EOD month without chain.eod_month's unbounded lru_cache (a full month holds every symbol; keeping all
    96 in memory shut the runner down). _eod_index keeps only this index's rows per day."""
    return getattr(T.eod_month, "__wrapped__", T.eod_month)(ym)


def progress(msg: str):
    import resource
    import sys
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(f"[progress] {pd.Timestamp.now():%H:%M:%S} {msg} | peak RSS {rss:,.0f} MB", flush=True)
    sys.stdout.flush()


class Pricers:
    """DayPricer per (index, day), anchored by trend_options.ANCHOR (audit B04/B11: IV known at entry)."""

    def __init__(self, ix, m1, days, months=None):
        self.ix, self.r = ix, load("kite")["risk_free"]
        self.g1 = {d: g for d, g in m1.groupby(m1.index.date)}
        self.days = days
        self.eod_of = T._eod_index(months or month_nocache, ix)

    def get(self, day):
        """Cached per day (same object each call: identical prices, IVs computed once)."""
        if not hasattr(self, "_memo"):
            self._memo = {}
        if day not in self._memo:
            if len(self._memo) > 64:
                self._memo.clear()
            self._memo[day] = self._get(day)
        return self._memo[day]

    def _get(self, day):
        i = self.days.index(day) if day in self.days else -1
        e_day = self.eod_of(str(day))
        d1 = self.g1.get(day)
        if i < 0 or e_day.empty or d1 is None or d1.empty:
            return None
        exps = sorted(x for x in e_day["expiry"].unique() if x >= str(day))
        if not exps:
            return None
        dte = (pd.Timestamp(exps[0]) - pd.Timestamp(day)).days
        pr, _ = T.anchor_pricer(self.eod_of, self.g1, self.days, i, self.ix, self.r, dte)   # audit B04/B11
        return (pr, exps, d1) if pr is not None else None


def option_leg(P: Pricers, ix, t, opp_exit=None, idx_tgt=None, stop_mode="touch", idx_stop=None):
    got = P.get(pd.Timestamp(t["t_in"]).date())
    if got is None:
        return dict(skip="no pricer / EOD data")
    pr, exps, d1 = got
    m = d1[d1.index >= t["t_in"]]
    if m.empty:
        return dict(skip="no minute path")
    spot = float(m["open"].iloc[0])
    strike = round(spot / T.STEP[ix]) * T.STEP[ix] - t["side"] * T.STEP[ix]
    typ = "CE" if t["side"] > 0 else "PE"
    row = pr.contract(exps[0], strike, typ)
    if row is None:
        return dict(skip="strike not in bhavcopy")
    return opt_trade(ix, d1, t["t_in"], t["side"], t["stop"] if idx_stop is None else idx_stop, pr, exps[0],
                     row._asdict(), strike, idx_tgt=idx_tgt, opp_exit=opp_exit, stop_mode=stop_mode)


# ---------------- stats ----------------
def _means(rng, x: np.ndarray, n: int, cell_cap: int = 20_000_000) -> np.ndarray:
    """n bootstrap means of x, drawn in row chunks so memory stays ~cell_cap floats (a 5000 x 300k matrix at once
    shut the runner down). Same random stream as one rng.choice(x, (n, len(x))) call."""
    rows = max(1, cell_cap // max(len(x), 1))
    out = []
    for i in range(0, n, rows):
        out.append(rng.choice(x, (min(rows, n - i), len(x))).mean(1))
    return np.concatenate(out)


def boot(x, n=5000, seed=18):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 2:
        return (np.nan, np.nan)
    m = _means(np.random.default_rng(seed), x, n)
    return tuple(float(v) for v in np.percentile(m, [2.5, 97.5]))


def boot_diff(a, b, n=5000, seed=18):
    a, b = (np.asarray(v, float) for v in (a, b))
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if len(a) < 2 or len(b) < 2:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    d = _means(rng, a, n) - _means(rng, b, n)
    return tuple(float(v) for v in np.percentile(d, [2.5, 97.5]))


def max_dd(t: pd.DataFrame, col="net") -> float:
    if t.empty:
        return 0.0
    cum = t.sort_values("t_in")[col].cumsum()
    return float((cum.cummax().clip(lower=0) - cum).max())


def drag(t: pd.DataFrame) -> float:
    w = t[t.gross > 0].gross.sum()
    return float(t.cost.sum() / w * 100) if w > 0 else float("nan")


def dev(t):
    return t[pd.to_datetime(t.t_in) < LOCK]


def lockbox(t):
    return t[pd.to_datetime(t.t_in) >= LOCK]


def halves(t):
    y = pd.to_datetime(t.t_in).dt.year
    return t[y < HALF], t[y >= HALF]


def standalone_verdict(t, stress, sens_means, options=False) -> tuple[str, dict]:
    d = dev(t)
    x = d.net.to_numpy(float)
    lo, hi = boot(x)
    h1, h2 = (h.net.mean() for h in halves(d))
    cd = d.ctrl.to_numpy(float) if "ctrl" in d else np.array([])
    cd = cd[np.isfinite(cd)]
    dlo, dhi = boot_diff(x, cd) if len(cd) else (np.nan, np.nan)
    st = dev(stress).net.mean() if len(stress) else np.nan
    lb = lockbox(t)
    m = dict(n=len(x), mean=np.nanmean(x) if len(x) else np.nan, lo=lo, hi=hi, h1=h1, h2=h2, stress=st,
             ctrl=np.nanmean(cd) if len(cd) else np.nan, dlo=dlo, dhi=dhi, sens=sens_means,
             lb_n=len(lb), lb_mean=lb.net.mean() if len(lb) else np.nan, drag=drag(d), dd=max_dd(d), total=np.nansum(x))
    if m["n"] < 30:
        v = "PARK-INCONCLUSIVE (n < 30)"
    elif hi < 0 or (h1 <= 0 and h2 <= 0):
        v = "KILL"
    elif (lo > 0 and h1 > 0 and h2 > 0 and st > 0 and all(s > 0 for s in sens_means.values())
          and (options or dlo > 0)):
        v = "KEEP"
        if m["lb_n"] >= 30 and m["lb_mean"] < 0:
            v = "PARK-INCONCLUSIVE (lockbox negative)"
    else:
        v = "PARK-INCONCLUSIVE"
    if options and v == "KEEP":
        v = "PARK-INCONCLUSIVE (leaning KEEP; pricer gate unmet)"
    elif options and v == "KILL":
        v = "PARK-INCONCLUSIVE (leaning KILL; pricer gate unmet)"
    return v, m


def overlay_verdict(diff_ci, halves_diff, sens_diff, n_kept_halves=None, capped=False) -> str:
    lo, hi = diff_ci
    if n_kept_halves is not None and min(n_kept_halves) < 30:
        v = "PARK-INCONCLUSIVE (kept n < 30 in a half)" if not (hi < 0) else "KILL"
    elif hi < 0:
        v = "KILL"
    elif lo > 0 and all(x > 0 for x in halves_diff) and all(x > 0 for x in sens_diff.values()):
        v = "KEEP"
    else:
        v = "PARK-INCONCLUSIVE"
    if capped and v in ("KEEP", "KILL"):
        v = f"PARK-INCONCLUSIVE (leaning {v}; pricer gate unmet)"
    return v


# ---------------- runners ----------------
SETUPS = {"H018a": signals_a, "H018b": signals_b}


def structure_tf(df5, minutes, p):
    b = S.resample(df5, minutes)
    st, _ = S.track(b, p)
    return b, st


def stocks_standalone(frames: dict, p=BASE, with_control=True) -> dict:
    out = {k: dict(trades=[], stress=[], ctrl=[]) for k in SETUPS}
    for sym, df5 in frames.items():
        b, st = structure_tf(df5, 15, p)
        for k, fn in SETUPS.items():
            tr = simulate(b, st, fn(b, st))
            if not tr:
                continue
            for t in tr:
                t["sym"] = sym
            pt = priced(tr, price_cash)
            if with_control:
                pt["ctrl"] = control_net(b, st, tr, price_cash)
                out[k]["stress"].append(priced(tr, price_cash, slip_mult=2.0, charge_mult=1.5))
            out[k]["trades"].append(pt)
    return {k: dict(trades=_cat(v["trades"]), stress=_cat(v["stress"])) for k, v in out.items()}


def _cat(L):
    L = [x for x in L if len(x)]
    return pd.concat(L, ignore_index=True) if L else pd.DataFrame(columns=["t_in", "net", "gross", "cost"])


def index_standalone(data: dict, p=BASE, with_control=True, options=True, months=None) -> dict:
    out = {k: dict(trades=[], stress=[], ctrl=[], opt=[]) for k in SETUPS}
    for ix, (m1, m5) in data.items():
        m5 = m5[m5.index >= T.START[ix]]
        b, st = structure_tf(m5, 15, p)
        P = Pricers(ix, m1, sorted(set(m5.index.date)), months) if options else None
        for k, fn in SETUPS.items():
            tr = simulate(b, st, fn(b, st))
            for t in tr:
                t["ix"] = ix
            if not tr:
                continue
            pt = pd.DataFrame([{**t, **price_fut(t, ix)} for t in tr])
            if with_control:
                pt["ctrl"] = control_net(b, st, tr, lambda t_, ix=ix: price_fut(t_, ix))
                out[k]["stress"].append(pd.DataFrame([{**t, **price_fut(t, ix, 2.0, 1.5)} for t in tr]))
            out[k]["trades"].append(pt)
            if options:
                rows = []
                for t in tr:
                    opp = t["t_out"] if t["why"] == "opposite" else None
                    rows.append({**{x: t[x] for x in ("ix", "t_in", "side", "stop", "target", "why")},
                                 **option_leg(P, ix, t, opp_exit=opp, idx_tgt=t["target"])})
                out[k]["opt"].append(pd.DataFrame(rows))
    res = {}
    for k, v in out.items():
        o = _cat(v["opt"])
        if len(o) and "skip" in o:
            o = o[o["skip"].isna()]
        res[k] = dict(trades=_cat(v["trades"]), stress=_cat(v["stress"]), opt=o)
    return res


def _states(df5, p):
    b15, s15 = structure_tf(df5, 15, p)
    b60, s60 = structure_tf(df5, 60, p)
    return s15, s60


def _opp_end_times(s15: pd.DataFrame, side: int) -> pd.DatetimeIndex:
    """End times of 15m bars that closed with a structure event against `side`."""
    ev = s15.event.map(lambda e: BULLISH.get(e, 0) if e else 0)
    return S.bar_end(s15.index[ev.to_numpy() == -side], 15)


def gapgo_overlay(frames: dict, sig: pd.DataFrame, p=BASE) -> pd.DataFrame:
    """Per gapgo_v1 signal: baseline (stop or 15:15) and trail X, both simulated on 5m by this code,
    plus 15m / 60m alignment at the signal bar's end."""
    from .mgmt_ab import path
    rows, cur, s15, s60 = [], None, None, None
    for s in sig.sort_values(["sym", "t_in"]).itertuples():
        if s.sym != cur:
            cur = s.sym
            s15, s60 = _states(frames[s.sym], p)
        side, entry, stop = int(s.side), float(s.px_in), float(s.stop)
        risk = abs(entry - stop)
        qty = math.floor(min(RISK_RS / risk, NOTIONAL / entry)) if risk > 0 else 0
        bars = path(frames[s.sym], s.t_in, side) if qty >= 1 else []
        if not bars:
            continue
        t_dec = pd.Timestamp(s.t_in) + pd.Timedelta(minutes=5)
        a15, a60 = S.state_at(s15, 15, t_dec), S.state_at(s60, 60, t_dec)
        want = "BULL" if side > 0 else "BEAR"
        opp = set(_opp_end_times(s15, side))
        res = {}
        for name in ("base", "trail"):
            px, why = None, None
            for bb in bars:
                if (side > 0 and bb.l <= stop) or (side < 0 and bb.h >= stop):
                    px, why = (min(bb.o, stop) if side > 0 else max(bb.o, stop)), "stop"
                    break
                if name == "trail" and (bb.t + pd.Timedelta(minutes=5)) in opp:
                    px, why = bb.c, "structure"
                    break
                if bb.session_end:
                    px, why = bb.c, "15:15"
                    break
            if px is None:
                px, why = bars[-1].c, "15:15"
            rt = C.round_trip("equity_intraday", entry, px, qty, side, "NSE")
            res[name] = (rt["net"], rt["gross"] + rt["slippage"], rt["charges"] + rt["slippage"], why)
        rows.append(dict(sym=s.sym, t_in=pd.Timestamp(s.t_in), side=side, qty=qty,
                         al15=bool(a15 is not None and a15.trend_state == want),
                         al60=bool(a60 is not None and a60.trend_state == want),
                         net=res["base"][0], gross=res["base"][1], cost=res["base"][2], why=res["base"][3],
                         trail_net=res["trail"][0], trail_gross=res["trail"][1], trail_cost=res["trail"][2],
                         trail_why=res["trail"][3]))
    return pd.DataFrame(rows)


def h014_overlay(data: dict, p=BASE, months=None) -> pd.DataFrame:
    """H014 trades (live 13:30 rule, live days), alignment at 13:30, baseline vs trail X re-priced by opt_trade."""
    rows = []
    for ix, (m1, m5) in data.items():
        m5 = m5[m5.index >= T.START[ix]]
        s15, s60 = _states(m5, p)
        days = sorted(set(m5.index.date))
        g5 = {d: g for d, g in m5.groupby(m5.index.date)}
        P = Pricers(ix, m1, days, months)
        for d in days:
            sig = T.signal(g5[d])
            if not sig:
                continue
            got = P.get(d)
            if got is None:
                continue
            pr, exps, d1 = got
            i = days.index(d)
            nxt = str(days[i + 1]) if i + 1 < len(days) else None
            if exps[0] not in (str(d), nxt):                    # live rule: expiry day or the day before
                continue
            t0 = pd.Timestamp(f"{d} 13:30")
            side = sig["side"]
            want = "BULL" if side > 0 else "BEAR"
            a15, a60 = S.state_at(s15, 15, t0), S.state_at(s60, 60, t0)
            opp = [x for x in _opp_end_times(s15, side) if x > t0 and x.date() == d]
            t = dict(t_in=t0, side=side, stop=sig["idx_stop"])
            base = option_leg(P, ix, t, stop_mode="close")
            if "skip" in base:
                continue
            tr = option_leg(P, ix, t, stop_mode="close", opp_exit=opp[0] if opp else None)
            rows.append(dict(ix=ix, t_in=t0, side=side, al15=bool(a15 is not None and a15.trend_state == want),
                             al60=bool(a60 is not None and a60.trend_state == want), net=base["net"],
                             gross=base["gross"], cost=base["cost"], why=base["opt_why"],
                             trail_net=tr.get("net", np.nan), trail_why=tr.get("opt_why")))
    return pd.DataFrame(rows)


def filter_stats(t: pd.DataFrame, col="O") -> dict:
    d = dev(t)
    k, x = d[d[col]], d[~d[col]]
    ci = boot_diff(k.net, x.net)
    hv = [(len(a[a[col]]), a[a[col]].net.mean() - a[~a[col]].net.mean()) for a in halves(d)]
    return dict(n=len(d), kept=len(k), mean_all=d.net.mean(), mean_kept=k.net.mean(), mean_drop=x.net.mean(),
                diff=k.net.mean() - x.net.mean(), ci=ci, halves=hv, total_all=d.net.sum(), total_kept=k.net.sum(),
                dd_all=max_dd(d), dd_kept=max_dd(k), drag_kept=drag(k) if len(k) else np.nan,
                lb=(len(lockbox(t)[lockbox(t)[col]]), lockbox(t)[lockbox(t)[col]].net.mean()))


def trail_stats(t: pd.DataFrame) -> dict:
    d = dev(t).dropna(subset=["trail_net"])
    diff = (d.trail_net - d.net).to_numpy()
    lo, hi = boot(diff)
    hv = [(h.trail_net - h.net).mean() for h in halves(d)]
    return dict(n=len(d), base=d.net.mean(), trail=d.trail_net.mean(), diff=diff.mean() if len(diff) else np.nan,
                ci=(lo, hi), halves=hv, dd_base=max_dd(d), dd_trail=max_dd(d, "trail_net"),
                exits=d.trail_why.value_counts().to_dict(),
                lb=(len(lockbox(t)), (lockbox(t).trail_net - lockbox(t).net).mean() if len(lockbox(t)) else np.nan))


# ---------------- report ----------------
def rs(v):
    return "n/a" if v is None or (isinstance(v, float) and not np.isfinite(v)) else f"{v:+,.0f}"


def report(R: dict) -> str:
    L = ["# H018 - Rule-based SMC market structure (results)", "",
         "Pre-registration: H018_smc_structure_prereg.md (frozen before these results). Development = 2019 to Jun 2026;",
         "lockbox = Jul 2026 onward (shown last, read after the verdict). Rs per trade after full costs.",
         "Index option prices are SEMI-SYNTHETIC -> option verdicts are capped at PARK. Research only - no live signal.", ""]
    L += ["## H018a / H018b - standalone", "",
          "| Test | Verdict | n (dev) | Rs/trade (95% CI) | 2019-22 | 2023-26 | Stress | ±20% (N=2/N=4/k=0.8/k=1.2) | Random-dir control | Setup - control (CI) | Cost drag | Max DD | Lockbox n / Rs |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, v, m in R["standalone"]:
        sens = "/".join(rs(m["sens"].get(k)) for k in SENS)
        L.append(f"| {name} | **{v}** | {m['n']} | {rs(m['mean'])} ({rs(m['lo'])}..{rs(m['hi'])}) | {rs(m['h1'])} | "
                 f"{rs(m['h2'])} | {rs(m['stress'])} | {sens} | {rs(m['ctrl'])} | "
                 f"{rs(m['mean'] - m['ctrl']) if np.isfinite(m['ctrl']) else 'n/a'} ({rs(m['dlo'])}..{rs(m['dhi'])}) | "
                 f"{m['drag']:.0f}% | {rs(m['dd'])} | {m['lb_n']} / {rs(m['lb_mean'])} |")
    L += ["", "Baselines (same period, same cost model): " + R.get("baselines", ""), ""]
    L += ["## H018c - structure overlays", "",
          "| Base | Test | Verdict | n dev | Kept | Rs/trade all -> kept (dropped) | Kept - dropped (CI) | Halves (n kept, diff) | ±20% diff | Total Rs all -> kept | Max DD all -> kept | Lockbox kept n / Rs |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for base, name, v, f, sens in R["filters"]:
        hv = "; ".join(f"{n} / {rs(x)}" for n, x in f["halves"])
        L.append(f"| {base} | {name} | **{v}** | {f['n']} | {f['kept']} | {rs(f['mean_all'])} -> {rs(f['mean_kept'])} "
                 f"({rs(f['mean_drop'])}) | {rs(f['diff'])} ({rs(f['ci'][0])}..{rs(f['ci'][1])}) | {hv} | "
                 f"{'/'.join(rs(x) for x in sens.values())} | {rs(f['total_all'])} -> {rs(f['total_kept'])} | "
                 f"{rs(f['dd_all'])} -> {rs(f['dd_kept'])} | {f['lb'][0]} / {rs(f['lb'][1])} |")
    L += ["", "| Base | Trailing exit X | Verdict | n dev | Rs/trade base -> X | X - base (CI) | Halves | ±20% diff | Max DD base -> X | X exits | Lockbox n / diff |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for base, v, f, sens in R["trails"]:
        L.append(f"| {base} | 15m invalidation break | **{v}** | {f['n']} | {rs(f['base'])} -> {rs(f['trail'])} | "
                 f"{rs(f['diff'])} ({rs(f['ci'][0])}..{rs(f['ci'][1])}) | {'/'.join(rs(x) for x in f['halves'])} | "
                 f"{'/'.join(rs(x) for x in sens.values())} | {rs(f['dd_base'])} -> {rs(f['dd_trail'])} | "
                 f"{f['exits']} | {f['lb'][0]} / {rs(f['lb'][1])} |")
    L += ["", "## Notes", ""] + [f"- {x}" for x in R.get("notes", [])]
    return "\n".join(L) + "\n"


def load_frames():
    from ...stocks import SDIR
    frames = {}
    for f in sorted(SDIR.glob("*_5minute.parquet")):
        df = pd.read_parquet(f)
        df = df[(df.index >= "2018-12-01") & (df.index.time >= time(9, 15)) & (df.index.time <= time(15, 25))]
        df = df[(df[["open", "high", "low", "close"]] > 0).all(axis=1)]
        if len(df) < 5000:
            continue
        df["day"] = df.index.date
        frames[f.name.replace("_5minute.parquet", "")] = df
    return frames


_FR: dict = {}
_SIG = None


def _stock_job(name):
    """One parameter set over the whole stock universe (run in a forked worker; frames are inherited)."""
    p = BASE if name == "base" else SENS[name]
    return name, stocks_standalone(_FR, p, with_control=(name == "base")), gapgo_overlay(_FR, _SIG, p)


def stock_jobs(frames, sig) -> dict:
    import multiprocessing as mp
    import os
    from concurrent.futures import ProcessPoolExecutor
    global _FR, _SIG
    _FR, _SIG = frames, sig
    names = ["base", *SENS]
    try:
        with ProcessPoolExecutor(max_workers=min(len(names), os.cpu_count() or 1), mp_context=mp.get_context("fork")) as ex:
            return {n: (a, g) for n, a, g in ex.map(_stock_job, names)}
    except Exception as e:                                  # fall back to serial (same results, slower)
        print(f"::warning::parallel stock jobs failed ({e!r}); running serially")
        return {n: (a, g) for n, a, g in map(_stock_job, names)}


def main():
    from . import mgmt_ab as M
    R = dict(standalone=[], filters=[], trails=[], notes=[])
    idx = {}
    for ix in ("NIFTY", "BANKNIFTY", "SENSEX"):
        try:
            idx[ix] = T.load_index(ix)
        except FileNotFoundError:
            R["notes"].append(f"{ix}: no index candles")
    frames = load_frames()
    R["notes"].append(f"stocks loaded: {len(frames)}")
    trades_out = []
    # standalone: stocks cash MIS (+ gapgo overlays), all parameter sets in parallel
    sig = M.signals(frames)
    jobs = stock_jobs(frames, sig)
    st_base = jobs["base"][0]
    st_sens = {k: jobs[k][0] for k in SENS}
    for k in SETUPS:
        sm = {s: dev(st_sens[s][k]["trades"]).net.mean() for s in SENS}
        v, m = standalone_verdict(st_base[k]["trades"], st_base[k]["stress"], sm)
        R["standalone"].append((f"{k} cash MIS stocks", v, m))
        trades_out.append(st_base[k]["trades"].assign(test=f"{k}_cash"))
    # standalone: index futures-equivalent + options
    ix_base = index_standalone(idx)
    ix_sens = {k: index_standalone(idx, p, with_control=False, options=False) for k, p in SENS.items()}
    for k in SETUPS:
        sm = {s: dev(ix_sens[s][k]["trades"]).net.mean() for s in SENS}
        v, m = standalone_verdict(ix_base[k]["trades"], ix_base[k]["stress"], sm)
        R["standalone"].append((f"{k} index futures-equivalent", v, m))
        o = ix_base[k]["opt"]
        if len(o):
            v2, m2 = standalone_verdict(o, o, sm, options=True)   # sensitivity = futures-equivalent; stress n/a
            m2["stress"] = np.nan
            R["standalone"].append((f"{k} index 1-ITM options (semi-synthetic)", v2, m2))
            trades_out.append(o.assign(test=f"{k}_opt"))
        trades_out.append(ix_base[k]["trades"].assign(test=f"{k}_fut"))
    # H018c gapgo_v1
    g = jobs["base"][1]
    g_sens = {k: jobs[k][1] for k in SENS}
    base_note = [f"gapgo_v1 dev {rs(dev(g).net.mean())}/trade n={len(dev(g))} (H012 published eod +16)"]
    for col, nm, primary in (("O", "15m AND 60m aligned (primary)", True), ("al15", "15m aligned (O1)", False),
                             ("al60", "60m aligned (O2)", False)):
        for t in [g, *g_sens.values()]:
            t["O"] = t.al15 & t.al60
        f = filter_stats(g, col)
        sens = {k: filter_stats(t, col)["diff"] for k, t in g_sens.items()}
        v = overlay_verdict(f["ci"], [x for _, x in f["halves"]], sens, [n for n, _ in f["halves"]]) if primary \
            else "reported only"
        R["filters"].append(("gapgo_v1 cash MIS", nm, v, f, sens))
    tr = trail_stats(g)
    tsens = {k: trail_stats(t)["diff"] for k, t in g_sens.items()}
    R["trails"].append(("gapgo_v1 cash MIS", overlay_verdict(tr["ci"], tr["halves"], tsens), tr, tsens))
    trades_out.append(g.assign(test="H018c_gapgo"))
    # H018c H014
    h = h014_overlay(idx)
    if len(h):
        h_sens = {k: h014_overlay(idx, p) for k, p in SENS.items()}
        for t in [h, *h_sens.values()]:
            t["O"] = t.al15 & t.al60
        base_note.append(f"H014 (re-simulated here) dev {rs(dev(h).net.mean())}/trade n={len(dev(h))} (published +1,254 n=142)")
        for col, nm, primary in (("O", "15m AND 60m aligned (primary)", True), ("al15", "15m aligned (O1)", False),
                                 ("al60", "60m aligned (O2)", False)):
            f = filter_stats(h, col)
            sens = {k: filter_stats(t, col)["diff"] for k, t in h_sens.items()}
            v = overlay_verdict(f["ci"], [x for _, x in f["halves"]], sens, [n for n, _ in f["halves"]],
                                capped=True) if primary else "reported only"
            R["filters"].append(("H014 index options", nm, v, f, sens))
        tr = trail_stats(h)
        tsens = {k: trail_stats(t)["diff"] for k, t in h_sens.items()}
        R["trails"].append(("H014 index options", overlay_verdict(tr["ci"], tr["halves"], tsens, capped=True), tr, tsens))
        trades_out.append(h.assign(test="H018c_h014"))
    R["baselines"] = "; ".join(base_note)
    txt = report(R)
    (RESULTS / "H018abc.md").write_text(txt)
    pd.concat([t for t in trades_out if len(t)], ignore_index=True).to_csv(RESULTS / "H018abc_trades.csv.gz", index=False)
    print(txt)


if __name__ == "__main__":
    main()
