"""H028 - the owner's option-buying strategy config (config/atlas/option_buying_strategies.json), 10 strategies.
Pre-registration (fixed before any result): results/atlas_v2/H028_prereg.md.

Event-driven per index and day, vectorised inside a day. Each strategy's entry_rules are PARSED from the config with a
safe expression evaluator (AST whitelist: and / or / not, comparisons, + - * /, ema(n), sma(x, n), max, min and the
named features below). Exit templates are parsed from exit_rules; an unknown template or an undefined name makes
the strategy UNTESTABLE instead of being guessed. Option prices are SEMI-SYNTHETIC (Black-Scholes on the real
1-minute index with the bhavcopy IV per strike, IV known at entry: audit B04/B11). Never executable prices.
  python -m algo.atlas.research.h028 -> results/atlas_v2/H028.md, H028_trades.csv.gz"""
from __future__ import annotations

import ast
import json
import operator as op
import re
from datetime import time
from functools import reduce
from pathlib import Path

import numpy as np
import pandas as pd

from .. import costs as C
from ..config import RESULTS
from ..options import pricing as P
from . import trend_options as T
from .h022 import day_paths
from .h027 import bars, daily
from .stockopt_vs_cash import lot_of

CFG = Path(__file__).resolve().parents[3] / "config" / "atlas" / "option_buying_strategies.json"
SLIP_REAL = 0.005             # REALISTIC: 0.5% of the option price per leg per side (measured near-ATM spread)
SPLIT = 2023
SEED = 28
N_STRIKES = 15                # delta search over ATM +- 15 strikes
UNAVAILABLE = {"volume"}      # index bars carry no volume
FUNCS = {"ema", "sma", "max", "min"}
LAZY = {"net_entry_cost", "small_debit_or_credit"}       # need the legs: evaluated at the candidate bar only
FEATURES = {"open", "high", "low", "close", "volume", "vwap", "orb_high", "orb_low", "india_vix_percentile",
            "iv_percentile", "range_high_2_5h", "range_low_2_5h", "is_expiry_day", "key_support_level",
            "key_resistance_level", "bull_choch_confirmed", "bear_choch_confirmed", "catalyst_within_24h",
            "daily_trend", "multi_day_consolidation_breakout"} | LAZY
INTRADAY, EVENT, SWING = ("5m", "1m_5m_mtf"), ("15m",), ("1h_1d",)
CONSOL_PCT, CONSOL_DAYS, SWING_DAYS, SMALL_DEBIT = 0.04, 10, 5, 0.0015
CHOCH_BARS, PIVOT = 6, 2
MIN_EXP_DAYS = 7
DAY_END = pd.Timedelta(hours=15, minutes=30)
ELECTIONS = set(pd.to_datetime(["2019-05-23", "2024-06-04"]).date)
MODEL_NAMES = {"gap_model": {"expected_gap_move_pct", "breakeven_move_pct"},
               "bias_model": {"directional_catalyst_bias"}}
SECONDARY = {"gap_model": ("secondary_implied_move", {"gap": "implied"}),
             "bias_model": ("secondary_trend_only", {"bias": "trend"})}


class Untestable(Exception):
    """A name or template the data cannot supply."""


# ---------------- safe rule evaluator ----------------
_CMP = {ast.Gt: op.gt, ast.Lt: op.lt, ast.GtE: op.ge, ast.LtE: op.le, ast.Eq: op.eq, ast.NotEq: op.ne}
_BIN = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv}


def parse(expr: str) -> ast.AST:
    src = re.sub(r"\bNOT\b", " not ", re.sub(r"\bOR\b", " or ", re.sub(r"\bAND\b", " and ", expr)))
    return ast.parse(src.strip(), mode="eval").body


def conjuncts(node) -> list:
    return list(node.values) if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And) else [node]


def names(node) -> set:
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} - FUNCS


def evaluate(node, env: dict):
    """Vectorised over numpy arrays in env (scalars broadcast). Missing name -> Untestable."""
    if isinstance(node, ast.BoolOp):
        v = [np.asarray(evaluate(x, env), bool) for x in node.values]
        return reduce(np.logical_and if isinstance(node.op, ast.And) else np.logical_or, v)
    if isinstance(node, ast.UnaryOp):
        x = evaluate(node.operand, env)
        if isinstance(node.op, ast.Not):
            return ~np.asarray(x, bool)
        if isinstance(node.op, ast.USub):
            return -np.asarray(x, float)
    if isinstance(node, ast.Compare):
        left, out = evaluate(node.left, env), True
        for o, c in zip(node.ops, node.comparators):
            right = evaluate(c, env)
            if type(o) not in _CMP:
                break
            with np.errstate(invalid="ignore"):
                out = np.logical_and(out, _CMP[type(o)](np.asarray(left), right))
            left = right
        else:
            return out
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        return _BIN[type(node.op)](np.asarray(evaluate(node.left, env), float), evaluate(node.right, env))
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in env:
            return env[node.id]
        raise Untestable(node.id)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCS and not node.keywords:
        a = [evaluate(x, env) for x in node.args]
        f = node.func.id
        if f == "ema":
            return env["__ema__"](int(a[0]))
        if f == "sma":
            return pd.Series(np.asarray(a[0], float)).rolling(int(a[1])).mean().to_numpy()
        return reduce(np.maximum if f == "max" else np.minimum, [np.asarray(x, float) for x in a])
    raise ValueError(f"unsupported rule syntax: {ast.dump(node)[:80]}")


# ---------------- config -> plan ----------------
def load_config(path=CFG) -> dict:
    return json.loads(Path(path).read_text())


def rule_exprs(s) -> dict:
    e = s["entry_rules"]
    return {k: e[k] for k in ("long_condition", "short_condition", "condition") if k in e}


def variants(s) -> dict:
    return s["variants"] if "variants" in s else {"": s["legs"]}


def exit_plan(s) -> dict:
    """Parse exit_rules into numbers / named templates. Percent rules mean a LOSS / GAIN of that % of the premium
    (value <= (1 - x) / >= (1 + x) of entry); width rules mean value >= x of the strike width."""
    ex, out = s["exit_rules"], {}
    for k in ("stop_loss", "take_profit", "trailing_stop"):
        txt = str(ex.get(k, ""))
        if not txt:
            continue
        m = re.match(r"([\d.]+)%_of_(option_premium|combined_debit|net_debit)", txt)
        if m:
            out[f"{k}_prem"] = float(m.group(1)) / 100
        m = re.match(r"([\d.]+)%_of_max_spread_width", txt)
        if m:
            out[f"{k}_width"] = float(m.group(1)) / 100
        m = re.search(r"([\d.]+)\s*\*\s*risk_per_trade|_or_([\d.]+)R$", txt)
        if m:
            out[f"{k}_R"] = float(m.group(1) or m.group(2))
        m = re.search(r"ema\((\d+)\)", txt)
        if m:
            out["trail_ema"] = int(m.group(1))
        for tmpl in ("opposite_orb_level_or_vwap", "pullback_swing_low_or_high", "sweep_candle_extreme",
                     "opposing_liquidity_pool", "underlying_reenters_consolidation_zone", "trail_on_runaway_trend",
                     "partial_scale_out", "immediate_post_event"):
            if tmpl in txt:
                out[tmpl] = True
        if re.search(r"close [<>] swing_(low|high)", txt):
            out["swing_stop"] = True
        if not any(x.startswith(k) for x in out) and not any(t in txt for t in ("orb", "swing", "sweep", "trail",
                                                                                "reenters", "ema(")):
            raise Untestable(f"exit template '{txt}'")
    if "eod_square_off" in ex:
        out["eod"] = time(*map(int, ex["eod_square_off"].split(":")))
    for k in ("min_dte_exit", "max_hold_post_event_minutes"):
        if k in ex:
            out[k] = ex[k]
    return out


def plan(s) -> dict:
    """How the strategy can be run: as specified, as a labelled DEVIATION (unavailable clauses dropped) or not."""
    ns = set().union(*(names(parse(x)) for x in rule_exprs(s).values()))
    defined = FEATURES.union(*(v for k, v in MODEL_NAMES.items() if k in s))
    undefined = ns - defined
    try:
        ex = exit_plan(s)
    except Untestable as e:
        return dict(status=f"UNTESTABLE ({e})", runs=[])
    if undefined:
        return dict(status="UNTESTABLE (undefined: " + ", ".join(sorted(undefined)) + ")", runs=[])
    if ns & UNAVAILABLE:
        return dict(status="UNTESTABLE as specified (no index volume); DEVIATION run without the volume clauses",
                    runs=[("deviation", set(ns & UNAVAILABLE), {})], exit=ex)
    runs = [("as_specified", set(), {})] + [(SECONDARY[k][0], set(), SECONDARY[k][1]) for k in MODEL_NAMES
                                            if k in s and ns & MODEL_NAMES[k]]
    if any(k in s for k in MODEL_NAMES):
        runs.append(("validation_close_iv", set(), {"close_iv": True}))
    st = "tested as specified" + (" (inputs defined by the config's " + ", ".join(k for k in MODEL_NAMES if k in s)
                                  + ", H028b)" if any(k in s for k in MODEL_NAMES) else "")
    return dict(status=st, runs=runs, exit=ex)


def compile_rules(s, drop=()) -> dict:
    """Rule ASTs with every conjunct naming a dropped name removed; LAZY conjuncts split off."""
    out = {}
    for k, x in rule_exprs(s).items():
        cj = [c for c in conjuncts(parse(x)) if not (names(c) & set(drop))]
        vec, lazy = [c for c in cj if not names(c) & LAZY], [c for c in cj if names(c) & LAZY]
        out[k] = (vec, lazy)
    return out


def eval_all(parts, env, n) -> np.ndarray:
    m = np.ones(n, bool)
    for c in parts:
        m &= np.broadcast_to(np.asarray(evaluate(c, env), bool), (n,))
    return m


# ---------------- costs ----------------
def settle(legs, e_px, x_px, v0, x, lot, exch, slip, extra_orders=0) -> dict:
    """legs: [(K, ty, q)] (q > 0 bought). v0 / x: position value per unit (sum q * price) at entry / exit (x may be
    a level fill); e_px / x_px: per-leg prices for slippage and charges. Net = mid gross - slippage - charges."""
    mid = (x - v0) * lot
    sl = slip * sum(abs(q) * (e + xx) for (_, _, q), e, xx in zip(legs, e_px, x_px)) * lot
    buy = sum(q * e * lot if q > 0 else -q * xx * lot for (_, _, q), e, xx in zip(legs, e_px, x_px))
    sell = sum(q * xx * lot if q > 0 else -q * e * lot for (_, _, q), e, xx in zip(legs, e_px, x_px))
    ch = C.charges("options", buy, sell, 2 * len(legs) + extra_orders, exch)
    return dict(net=mid - sl - ch, mid_gross=mid, charges=ch, slippage=sl)


# ---------------- engine ----------------
def _ivp_map() -> dict:
    from . import regime
    s = regime.table()["ivp"].shift(1)                         # the PREVIOUS session's close
    return {d: float(v) for d, v in s.items()}


def _events() -> set:
    from . import regime
    return set(regime.EVENTS)


class Engine:
    def __init__(self, ix, cfg, data=None, months=None, ivp=None, events=None, pricers=None):
        from .h018 import Pricers
        self.ix, self.cfg, self.g = ix, cfg, cfg["global_filters"]
        m1, m5 = data if data else T.load_index(ix)
        start = T.START.get(ix, "2019-01-01")
        self.m1, self.m5 = m1[m1.index >= start], m5[m5.index >= start]
        self.days = sorted(set(self.m1.index.date))
        self.g1 = {d: g for d, g in self.m1.groupby(self.m1.index.date)}
        self.g5 = {d: g for d, g in self.m5.groupby(self.m5.index.date)}
        self.P = pricers if pricers is not None else Pricers(ix, self.m1, self.days, months)
        self.ivp = _ivp_map() if ivp is None else ivp
        self.events = _events() if events is None else set(events)
        self.exch, self.step = T.EXCH.get(ix, "NSE"), T.STEP.get(ix, 50)
        self.ema5 = {}
        tp = (self.m1["high"] + self.m1["low"] + self.m1["close"]) / 3        # VWAP proxy: equal weight (no volume)
        key = self.m1.index.date
        vw1 = tp.groupby(key).cumsum() / tp.groupby(key).cumcount().add(1)
        self.vwap5 = vw1.reindex(self.m5.index + pd.Timedelta(minutes=4), method="ffill").to_numpy()
        self.pos5 = pd.Series(np.arange(len(self.m5)), index=self.m5.index)
        d = daily(self.m1)
        self.daily = d
        e20, e50 = d.close.ewm(span=20, adjust=False).mean(), d.close.ewm(span=50, adjust=False).mean()
        tr = np.where((d.close > e50) & (e20 > e50), "BULLISH", np.where((d.close < e50) & (e20 < e50), "BEARISH",
                                                                         "NEUTRAL"))
        tr[:50] = "NEUTRAL"                                       # EMA50 warm-up
        self.trend = pd.Series(tr, index=d.index.date).shift(1).fillna("NEUTRAL")      # known before today
        self.prev_hi, self.prev_lo = (pd.Series(d[c].shift(1).values, index=d.index.date) for c in ("high", "low"))
        self.swing_lo = pd.Series(d.low.shift(1).rolling(SWING_DAYS).min().values, index=d.index.date)
        self.swing_hi = pd.Series(d.high.shift(1).rolling(SWING_DAYS).max().values, index=d.index.date)
        hi10, lo10 = d.high.shift(1).rolling(CONSOL_DAYS).max(), d.low.shift(1).rolling(CONSOL_DAYS).min()
        ok = (hi10 - lo10) / d.close.shift(1) <= CONSOL_PCT
        self.r10 = pd.DataFrame(dict(hi=hi10.values, lo=lo10.values, ok=ok.values), index=d.index.date)
        pc = d.close.shift(1)
        trv = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
        self.atr_pct = dict(zip(d.index.date, (100 * trv.rolling(14).mean() / d.close).to_numpy()))
        self.dpos = {x: k for k, x in enumerate(d.index.date)}
        gaps = (100 * (d.open / pc - 1)).abs()
        self.event_gaps = {x: float(g) for x, g in zip(d.index.date, gaps.to_numpy())
                           if x in self.events and np.isfinite(g)}
        self.h1 = bars(self.m1, 60)
        self.h1["date"] = self.h1.index.date
        self.ema1 = {}

    # ---- helpers ----
    def ivp_of(self, day) -> float:
        return self.ivp.get(day, np.nan)

    def ema_fn(self, cache, close: pd.Series, sl):
        def f(n):
            if n not in cache:
                cache[n] = close.ewm(span=n, adjust=False).mean().to_numpy()
            return cache[n][sl]
        return f

    def pick(self, pr, exp, S, t, ty, target, avoid=None):
        atm = round(S / self.step) * self.step
        tau = P.t_years(t, pd.Timestamp(f"{exp} 15:30"))
        best = None
        for k in atm + self.step * np.arange(-N_STRIKES, N_STRIKES + 1):
            if avoid is not None and float(k) == float(avoid):
                continue
            v = pr.iv(exp, float(k), ty)
            if v is None or not np.isfinite(v):
                continue
            d = abs(P.greeks(S, float(k), tau, v, pr.r, 1 if ty == "CE" else -1)["delta"])
            if best is None or abs(d - abs(target)) < best[0]:
                best = (abs(d - abs(target)), float(k), float(v))
        return best[1:] if best else None

    def build(self, pr, exp, legs_cfg, side, S, t, ivp, single_buy_filter=True):
        """Resolve legs to strikes by target delta, apply the naked-buying IV filter. -> (legs [(K, ty, q, iv)], lot,
        hedged) or None."""
        out = []
        for L in legs_cfg:
            ty = L["option_type"] if L["option_type"] in ("CE", "PE") else ("CE" if side > 0 else "PE")
            got = self.pick(pr, exp, S, t, ty, L["target_delta"])
            if got is None:
                return None
            q = L.get("qty_multiplier", 1) * (1 if L["action"] == "BUY" else -1)
            out.append((got[0], ty, q, got[1], abs(L["target_delta"])))
        hedged = False
        naked = len(out) == 1 and out[0][2] > 0
        if (single_buy_filter and naked and np.isfinite(ivp) and ivp > self.g["max_iv_percentile_for_naked_buying"]
                and self.g.get("fallback_high_iv_mode") == "debit_spread"):
            K, ty, q, v, dl = out[0]
            h = self.pick(pr, exp, S, t, ty, dl / 2, avoid=K)
            if h is None:
                return None
            out.append((h[0], ty, -q, h[1], dl / 2))
            hedged = True
        row = pr.contract(exp, out[0][0], out[0][1])
        if row is None:
            return None
        lot, _ = lot_of(row._asdict())
        if not np.isfinite(lot):
            return None
        return [x[:4] for x in out], lot, hedged

    def px(self, legs, S, t, exp, r):
        tau = P.t_years(t, pd.Timestamp(f"{exp} 15:30"))
        return [float(P.price(S, K, tau, v, r, 1 if ty == "CE" else -1)) for K, ty, q, v in legs]

    def book(self, rows, sid, run, legs, lot, exp, e_px, x_px, v0, x, t_in, t_out, side, why, hedged, extra=0,
             variant=""):
        q = [(K, ty, qq) for K, ty, qq, _ in legs]
        a = settle(q, e_px, x_px, v0, x, lot, self.exch, self.g["slippage_bps"] / 1e4, extra)
        b = settle(q, e_px, x_px, v0, x, lot, self.exch, SLIP_REAL, extra)
        rows.append(dict(strat=sid, run=run, ix=self.ix, variant=variant, side=side, t_in=str(t_in), t_out=str(t_out),
                         year=pd.Timestamp(t_in).year, exit_day=str(pd.Timestamp(t_out).date()), exp=exp, why=why,
                         lot=lot, legs=";".join(f"{'+' if qq > 0 else ''}{qq}{ty}{K:g}" for K, ty, qq, _ in legs),
                         hedged=hedged, debit=v0 * lot, mid_gross=a["mid_gross"], net_cfg=a["net"],
                         net_real=b["net"], charges=a["charges"]))

    # ---- intraday (01-04) ----
    def env5(self, day, b5, sid_ctx):
        i0, n = int(self.pos5[b5.index[0]]), len(b5)
        sl = slice(i0, i0 + n)
        prev = self.days[self.days.index(day) - 1]
        ivp = self.ivp_of(day)
        env = {c: b5[c].to_numpy(float) for c in ("open", "high", "low", "close")}
        env.update(vwap=self.vwap5[sl], india_vix_percentile=ivp, iv_percentile=ivp,
                   key_support_level=float(self.prev_lo.get(day, np.nan)),
                   key_resistance_level=float(self.prev_hi.get(day, np.nan)), is_expiry_day=sid_ctx["is_exp"],
                   __ema__=self.ema_fn(self.ema5, self.m5["close"], sl), prev_day=prev)
        return env

    @staticmethod
    def choch(b5, sup, res):
        """Per sweep bar: index of the confirming 5m bar (close beyond the last swing confirmed BEFORE the sweep,
        within CHOCH_BARS bars), else -1. Long and short."""
        H, L, Cl = (b5[c].to_numpy(float) for c in ("high", "low", "close"))
        n = len(H)
        sh, slo = np.full(n, np.nan), np.full(n, np.nan)       # last swing high / low confirmed at or before bar j
        for k in range(PIVOT, n - PIVOT):
            cj = k + PIVOT
            if H[k] > max(H[k - PIVOT:k].max(), H[k + 1:cj + 1].max()):
                sh[cj:] = H[k]
            if L[k] < min(L[k - PIVOT:k].min(), L[k + 1:cj + 1].min()):
                slo[cj:] = L[k]
        eb_l, eb_s = np.full(n, -1), np.full(n, -1)
        for j in range(1, n):
            lv_h, lv_l = sh[j - 1], slo[j - 1]                  # confirmed strictly before the sweep bar
            if L[j] < sup and Cl[j] > sup and np.isfinite(lv_h):
                hit = [m for m in range(j + 1, min(n, j + 1 + CHOCH_BARS)) if Cl[m] > lv_h]
                eb_l[j] = hit[0] if hit else -1
            if H[j] > res and Cl[j] < res and np.isfinite(lv_l):
                hit = [m for m in range(j + 1, min(n, j + 1 + CHOCH_BARS)) if Cl[m] < lv_l]
                eb_s[j] = hit[0] if hit else -1
        return eb_l, eb_s

    def intraday_signal(self, s, rules, day, b5, is_exp):
        env = self.env5(day, b5, dict(is_exp=is_exp))
        n = len(b5)
        stamps = b5.index
        close_t = stamps + pd.Timedelta(minutes=5)
        d0 = stamps[0].normalize()
        orb_m = s.get("orb_window_minutes", 15)
        rg = b5[stamps < d0 + pd.Timedelta(hours=9, minutes=15 + orb_m)]
        env.update(orb_high=float(rg.high.max()) if len(rg) else np.nan, orb_low=float(rg.low.min()) if len(rg)
                   else np.nan)
        w0, w1 = (time(*map(int, x.split(":"))) for x in s["entry_rules"]["entry_window"])
        ch = s["entry_rules"].get("consolidation_hours")
        if ch:
            a = d0 + pd.Timedelta(hours=w0.hour, minutes=w0.minute) - pd.Timedelta(hours=float(ch))
            cz = b5[(stamps >= a) & (close_t <= d0 + pd.Timedelta(hours=w0.hour, minutes=w0.minute))]
            env.update(range_high_2_5h=float(cz.high.max()) if len(cz) else np.nan,
                       range_low_2_5h=float(cz.low.min()) if len(cz) else np.nan)
        eb_l = eb_s = np.arange(n)
        ns = set().union(*(names(c) for v, _ in rules.values() for c in v))
        if ns & {"bull_choch_confirmed", "bear_choch_confirmed"}:
            eb_l, eb_s = self.choch(b5, env["key_support_level"], env["key_resistance_level"])
            env.update(bull_choch_confirmed=eb_l >= 0, bear_choch_confirmed=eb_s >= 0)
        best = None
        tt = np.array([t.time() for t in close_t])
        for side, key, eb in ((1, "long_condition", eb_l), (-1, "short_condition", eb_s)):
            if key not in rules:
                continue
            m = eval_all(rules[key][0], env, n)
            for j in np.flatnonzero(m):
                e = int(eb[j])
                if e < 0 or not (w0 <= tt[e] <= w1):
                    continue
                if best is None or e < best[0]:
                    best = (e, side, j)
                break
        if best is None:
            return None
        e, side, j = best
        return dict(side=side, bar=e, sig=j, c=float(b5.close.iloc[e]), t_entry=close_t[e], env=env, b5=b5)

    def intraday_trade(self, s, run, sig, pr, exps, d1, ex, rows):
        side, c, env, b5 = sig["side"], sig["c"], sig["env"], sig["b5"]
        eod = ex.get("eod", time(15, 15))
        after = d1[d1.index >= sig["t_entry"]]
        if after.empty or after.index[0].time() >= eod:
            return
        t_in, S0 = after.index[0], float(after.open.iloc[0])
        exp = exps[0]
        built = self.build(pr, exp, s["legs"], side, S0, t_in, self.ivp_of(t_in.date()))
        if built is None:
            return
        legs, lot, hedged = built
        e_px = self.px(legs, S0, t_in, exp, pr.r)
        v0 = sum(L[2] * p for L, p in zip(legs, e_px))
        if v0 <= 0:
            return
        if "stop_loss_prem" in ex:                                # option-level (04)
            return self._prem_trade(s, run, sig, pr, exp, legs, lot, hedged, d1, t_in, e_px, v0, ex, eod, rows)
        # index-level stop / target
        if ex.get("opposite_orb_level_or_vwap"):
            opp = env["orb_low"] if side > 0 else env["orb_high"]
            vw = float(env["vwap"][sig["bar"]])
            cand = [x for x in (opp, vw) if np.isfinite(x) and side * (c - x) > 0]
            stop = (max(cand) if side > 0 else min(cand)) if cand else np.nan
        elif ex.get("pullback_swing_low_or_high"):
            k = sig["bar"]
            w = b5.iloc[max(0, k - 2):k + 1]
            stop = float(w.low.min()) if side > 0 else float(w.high.max())
        elif ex.get("sweep_candle_extreme"):
            stop = float(b5.low.iloc[sig["sig"]]) if side > 0 else float(b5.high.iloc[sig["sig"]])
        else:
            raise Untestable("intraday stop template")
        R = side * (c - stop)
        if not np.isfinite(R) or R <= 0:
            return
        tgt = c + side * ex.get("take_profit_R", np.inf) * R
        if ex.get("opposing_liquidity_pool"):
            pool = float(self.prev_hi.get(t_in.date(), np.nan) if side > 0 else self.prev_lo.get(t_in.date(), np.nan))
            if np.isfinite(pool) and side * (pool - c) > 0 and side * (pool - tgt) < 0:
                tgt = pool
        trail = set()
        if "trail_ema" in ex:
            sl_ = slice(int(self.pos5[b5.index[0]]), int(self.pos5[b5.index[0]]) + len(b5))
            em = self.ema_fn(self.ema5, self.m5["close"], sl_)(ex["trail_ema"])
            ct = b5.index + pd.Timedelta(minutes=5)
            bad = (b5.close.to_numpy() < em) if side > 0 else (b5.close.to_numpy() > em)
            trail = {t for t, b in zip(ct, bad) if b and t > t_in}
        path = after[after.index.time < eod]
        S_x, t_x, why = None, None, "eod"
        for t, o, h, lo_ in zip(path.index, path.open.to_numpy(), path.high.to_numpy(), path.low.to_numpy()):
            if t in trail:
                S_x, t_x, why = float(o), t, "trail"
                break
            adv, fav = (lo_, h) if side > 0 else (h, lo_)
            if side * (adv - stop) <= 0:
                S_x, t_x, why = (min(stop, o) if side > 0 else max(stop, o)), t, "stop"
                break
            if np.isfinite(tgt) and side * (fav - tgt) >= 0:
                S_x, t_x, why = (max(tgt, o) if side > 0 else min(tgt, o)), t, "target"
                break
        if S_x is None:
            if path.empty:
                return
            S_x, t_x = float(path.close.iloc[-1]), path.index[-1] + pd.Timedelta(minutes=1)
        x_px = self.px(legs, S_x, t_x, exp, pr.r)
        x = sum(L[2] * p for L, p in zip(legs, x_px))
        self.book(rows, s["id"], run, legs, lot, exp, e_px, x_px, v0, x, t_in, t_x, side, why, hedged)

    def _prem_trade(self, s, run, sig, pr, exp, legs, lot, hedged, d1, t_in, e_px, v0, ex, eod, rows):
        paths, b = day_paths(pr, exp, [(K, ty, q) for K, ty, q, _ in legs], d1, t_in.time(), eod)
        if paths is None:
            return
        side = sig["side"]
        adv_k, fav_k = ("l", "h") if side > 0 else ("h", "l")
        comb = {k: sum(L[2] * paths[(L[0], L[1])][k] for L in legs) for k in ("o", "h", "l", "c")}
        o, c, adv, fav = comb["o"], comb["c"], comb[adv_k], comb[fav_k]
        v0 = float(o[0])
        e_px = [float(paths[(L[0], L[1])]["o"][0]) for L in legs]
        stop = (1 - ex["stop_loss_prem"]) * v0
        tp = (1 + ex.get("take_profit_prem", np.inf)) * v0
        partial = ex.get("partial_scale_out", False)
        x1 = j1 = None
        x, j_x, why = float(c[-1]), len(c) - 1, "eod"
        for j in range(len(c)):
            if x1 is None:
                if adv[j] <= stop:
                    x, j_x, why = float(min(stop, o[j])), j, "stop"
                    break
                if fav[j] >= tp:
                    x1, j1 = float(max(tp, o[j])), j
                    if not partial:
                        x, j_x, why = x1, j, "target"
                        break
                    continue
            elif adv[j] <= v0:
                x, j_x, why = float(min(v0, o[j])), j, "target_half+breakeven"
                break
        else:
            if x1 is not None:
                why = "target_half+eod"
        extra = 0
        x_leg = [float(paths[(L[0], L[1])]["c"][j_x]) for L in legs] if len(legs) > 1 else [x]
        if x1 is not None and partial:
            x1_leg = [float(paths[(L[0], L[1])]["c"][j1]) for L in legs] if len(legs) > 1 else [x1]
            x, x_leg, extra = 0.5 * x1 + 0.5 * x, [0.5 * a + 0.5 * b_ for a, b_ in zip(x1_leg, x_leg)], len(legs)
        t_x = b.index[j_x] + (pd.Timedelta(minutes=1) if why.endswith("eod") else pd.Timedelta(0))
        self.book(rows, s["id"], run, legs, lot, exp, e_px, x_leg, v0, x, t_in, t_x, side, why, hedged, extra)

    # ---- overnight 15m family (05-07) ----
    def gap_pct(self, i, model, opts, pr, exp, S0, t_in) -> float:
        """expected_gap_move_pct (H028b_prereg.md). PRIMARY: same-type event gap percentile when the next session is
        an event with enough history, else ATR multiple; SECONDARY 'implied': 0.85 x ATM straddle / S."""
        day, nxt = self.days[i], self.days[i + 1]
        if opts.get("gap") == "implied":
            atm = round(S0 / self.step) * self.step
            c, p = pr.price(exp, atm, "CE", S0, t_in), pr.price(exp, atm, "PE", S0, t_in)
            return np.nan if c is None or p is None else 85.0 * (c + p) / S0
        cat = nxt in self.events
        if cat:
            typ = nxt in ELECTIONS
            prior = [g for e, g in self.event_gaps.items() if e < nxt and (e in ELECTIONS) == typ]
            if len(prior) >= model.get("event_min_history", 5):
                return float(np.percentile(prior, model.get("event_percentile", 75)))
        k = model.get("atr_multiplier_catalyst", 1.5) if cat else model.get("atr_multiplier", 1.0)
        return k * float(self.atr_pct.get(day, np.nan))

    def bias(self, i, model, opts, pr, exp, S0, t_in) -> str:
        """directional_catalyst_bias (H028b_prereg.md): trend over lookback_days and 25-delta skew; PRIMARY needs
        both to agree, SECONDARY 'trend' uses the trend alone."""
        n = model.get("lookback_days", 5)
        if i < n:
            return "NEUTRAL"
        ret = 100 * (S0 / float(self.daily.close.iloc[self.dpos[self.days[i - n]]]) - 1)
        th = model.get("min_return_pct_threshold", 1.0)
        tr = "BULLISH" if ret >= th else "BEARISH" if ret <= -th else "NEUTRAL"
        if opts.get("bias") == "trend" or model.get("method") == "trend":
            return tr
        dl = model.get("skew_delta", 0.25)
        c, p = self.pick(pr, exp, S0, t_in, "CE", dl), self.pick(pr, exp, S0, t_in, "PE", dl)
        if c is None or p is None:
            return "NEUTRAL"
        sk, st = 100 * (c[1] - p[1]), model.get("skew_threshold_vol_pts", 1.5)
        sw = "BULLISH" if sk > st else "BEARISH" if sk < -st else "NEUTRAL"
        return tr if tr == sw else "NEUTRAL"

    def event_trade(self, s, run, rules, i, ex, rows, opts=None):
        opts = opts or {}
        day, nxt = self.days[i], self.days[i + 1]
        ivp = self.ivp_of(day)
        env = dict(iv_percentile=ivp, india_vix_percentile=ivp, catalyst_within_24h=nxt in self.events)
        vec, lazy = rules["condition"]
        allc = vec + lazy
        if not eval_all([c for c in allc if names(c) <= set(env)], env, 1)[0]:     # cheap clauses first
            return
        got, got2 = self.P.get(day), self.P.get(nxt)
        if got is None or got2 is None:
            return
        pr, exps, d1 = got
        a = d1[d1.index.time >= time(15, 0)]
        if a.empty:
            return
        t_in, S0 = a.index[0], float(a.open.iloc[0])
        later = [e for e in exps if e > str(nxt)]
        if not later:
            return
        exp = later[0]
        need = set().union(*(names(c) for c in allc))
        var, vname = variants(s), ""
        if "directional_catalyst_bias" in need:
            env["directional_catalyst_bias"] = self.bias(i, s.get("bias_model", {}), opts, pr, exp, S0, t_in)
            if not eval_all([c for c in allc if names(c) <= set(env)], env, 1)[0]:
                return
        if len(var) > 1:
            ks = [k for k in var if env.get("directional_catalyst_bias", "") in k]
            if not ks:
                return
            vname = ks[0]
        built = self.build(pr, exp, var[vname], 1, S0, t_in, ivp, single_buy_filter=False)
        if built is None:
            return
        legs, lot, _ = built
        e_px = self.px(legs, S0, t_in, exp, pr.r)
        v0 = sum(L[2] * p for L, p in zip(legs, e_px))
        if v0 <= 0:
            return
        if need & {"expected_gap_move_pct", "breakeven_move_pct"}:
            gm = s.get("gap_model", {})
            kc = [L[0] for L in legs if L[1] == "CE"]
            kp = [L[0] for L in legs if L[1] == "PE"]
            if not kc or not kp:
                return
            be = 100 * ((kc[0] + v0) - (kp[0] - v0)) / (2 * S0)
            env.update(breakeven_move_pct=be * (1 + gm.get("min_edge_buffer_pct", 0.0) / 100),
                       expected_gap_move_pct=self.gap_pct(i, gm, opts, pr, exp, S0, t_in))
        if not eval_all(allc, env, 1)[0]:
            return
        pr2, _, d2 = got2
        legs2 = [(K, ty, q, pr2.iv(exp, K, ty) or v) for K, ty, q, v in legs]    # the next session's own anchor
        if opts.get("close_iv"):                       # H028b validation: entry priced with the same (closer) IV
            e_px = self.px(legs2, S0, t_in, exp, pr2.r)
            v0 = sum(L[2] * p for L, p in zip(legs2, e_px))
            if v0 <= 0:
                return
        hold = ex.get("max_hold_post_event_minutes")
        dead = pd.Timestamp(nxt) + (pd.Timedelta(hours=9, minutes=15 + hold) if hold else DAY_END)
        b15 = bars(d2, 15)
        b15 = b15[b15["end"] <= dead]
        if b15.empty:
            return
        lo_, hi_ = (1 - ex.get("stop_loss_prem", 1)) * v0, (1 + ex.get("take_profit_prem", np.inf)) * v0
        for S_x, t_x in zip(b15.close.to_numpy(float), b15["end"]):
            x_px = self.px(legs2, S_x, t_x, exp, pr2.r)
            x = sum(L[2] * p for L, p in zip(legs2, x_px))
            why = "stop" if x <= lo_ else "target" if x >= hi_ else None
            if why:
                break
        else:
            why = "post_event" if hold else "next_session_close"
        self.book(rows, s["id"], run, legs, lot, exp, e_px, x_px, v0, x, t_in, t_x, 0, why, False, variant=vname)
        rows[-1]["event_eve"] = bool(nxt in self.events)

    # ---- 1h swing (08-10) ----
    def swing_masks(self, s, rules):
        h = self.h1
        dts = h["date"].to_numpy()
        ivp = np.array([self.ivp_of(d) for d in dts])
        r10 = self.r10.reindex(dts)
        cl = h.close.to_numpy(float)
        bo = np.where(r10.ok.fillna(False).to_numpy(bool) & (cl > r10.hi.to_numpy()), 1,
                      np.where(r10.ok.fillna(False).to_numpy(bool) & (cl < r10.lo.to_numpy()), -1, 0))
        env = dict(close=cl, open=h.open.to_numpy(float), high=h.high.to_numpy(float), low=h.low.to_numpy(float),
                   iv_percentile=ivp, india_vix_percentile=ivp,
                   daily_trend=self.trend.reindex(dts).fillna("NEUTRAL").to_numpy(object),
                   multi_day_consolidation_breakout=bo != 0, __ema__=self.ema_fn(self.ema1, h["close"], slice(None)))
        vec, lazy = rules["condition"]
        return eval_all(vec, env, len(h)), lazy, bo

    def swing_run(self, s, run, rules, ex, rows):
        m, lazy, bo = self.swing_masks(s, rules)
        h = self.h1
        em20 = self.ema_fn(self.ema1, h["close"], slice(None))(20)
        var = variants(s)
        pos, last_entry, pending = None, None, None
        days_h = {}
        for j, d in enumerate(h["date"].to_numpy()):
            days_h.setdefault(d, []).append(j)
        for day in self.days:
            idx = np.asarray(days_h.get(day, []), int)
            if not len(idx):
                continue
            got = self.P.get(day) if (pos is not None or pending is not None or m[idx].any()) else None
            if pos is not None and got is not None:
                pos["legs"] = [(K, ty, q, got[0].iv(pos["exp"], K, ty) or v) for K, ty, q, v in pos["legs"]]
            if pending is not None:
                if got is not None and day not in (pending["day"],):
                    d1 = got[2]
                    pos = self._swing_open(s, pending, got, d1.index[0], float(d1.open.iloc[0]), var, lazy)
                pending = None
            for j in idx:
                e = h["end"].iloc[j]
                S = float(h.close.iloc[j])
                if pos is not None and e > pos["t_in"]:
                    r = got[0].r if got else self.P.r
                    xp = self.px(pos["legs"], S, e, pos["exp"], r)
                    v = sum(L[2] * p for L, p in zip(pos["legs"], xp))
                    sd, why = pos["side"], None
                    if (pd.Timestamp(pos["exp"]).date() - day).days <= ex.get("min_dte_exit", 0):
                        why = "min_dte"
                    elif "stop_loss_prem" in ex and pos["v0"] > 0 and v <= (1 - ex["stop_loss_prem"]) * pos["v0"]:
                        why = "stop"
                    elif ex.get("swing_stop") and sd * (S - pos["swing"]) < 0:
                        why = "stop_swing"
                    elif ex.get("underlying_reenters_consolidation_zone") and pos["lo"] <= S <= pos["hi"]:
                        why = "stop_range"
                    elif "take_profit_width" in ex and v >= ex["take_profit_width"] * pos["width"]:
                        why = "target"
                    elif ex.get("trail_on_runaway_trend") and sd * (S - em20[j]) < 0:
                        why = "trail"
                    if why:
                        self.book(rows, s["id"], run, pos["legs"], pos["lot"], pos["exp"], pos["e_px"], xp, pos["v0"],
                                  v, pos["t_in"], e, sd, why, False, variant=pos["variant"])
                        pos = None
                if pos is None and m[j] and last_entry != day:
                    side = int(bo[j]) if len(var) > 1 else (1 if s["legs"][0]["option_type"] == "CE" else -1)
                    sig = dict(day=day, side=side, j=j)
                    if e >= pd.Timestamp(day) + DAY_END:
                        pending, last_entry = sig, day
                    elif got is not None:
                        d1 = got[2]
                        a = d1[d1.index >= e]
                        if len(a):
                            pos = self._swing_open(s, sig, got, a.index[0], float(a.open.iloc[0]), var, lazy)
                            last_entry = day if pos is not None else last_entry
        if pos is not None:                                       # data end: mark to market
            j = len(h) - 1
            xp = self.px(pos["legs"], float(h.close.iloc[j]), h["end"].iloc[j], pos["exp"], self.P.r)
            v = sum(L[2] * p for L, p in zip(pos["legs"], xp))
            self.book(rows, s["id"], run, pos["legs"], pos["lot"], pos["exp"], pos["e_px"], xp, pos["v0"], v,
                      pos["t_in"], h["end"].iloc[j], pos["side"], "data_end", False, variant=pos["variant"])

    def _swing_open(self, s, sig, got, t_in, S0, var, lazy):
        pr, exps, _ = got
        day = t_in.date()
        ok = [e for e in exps if (pd.Timestamp(e).date() - day).days >= MIN_EXP_DAYS]
        if not ok:
            return None
        exp, side = ok[0], sig["side"]
        vname = [k for k in var if (("CALL" in k) if side > 0 else ("PUT" in k))] if len(var) > 1 else [""]
        if not vname:
            return None
        built = self.build(pr, exp, var[vname[0]], side, S0, t_in, self.ivp_of(day), single_buy_filter=False)
        if built is None:
            return None
        legs, lot, _ = built
        e_px = self.px(legs, S0, t_in, exp, pr.r)
        v0 = sum(L[2] * p for L, p in zip(legs, e_px))
        if lazy and not eval_all(lazy, dict(net_entry_cost=v0, small_debit_or_credit=SMALL_DEBIT * S0), 1)[0]:
            return None
        sd = sig["day"]
        r10 = self.r10.loc[sd] if sd in self.r10.index else None
        return dict(legs=legs, lot=lot, exp=exp, e_px=e_px, v0=v0, t_in=t_in, side=side, variant=vname[0],
                    width=abs(legs[0][0] - legs[1][0]) if len(legs) > 1 else np.nan,
                    swing=float(self.swing_lo.get(sd, np.nan) if side > 0 else self.swing_hi.get(sd, np.nan)),
                    hi=float(r10.hi) if r10 is not None else np.nan, lo=float(r10.lo) if r10 is not None else np.nan)

    # ---- driver ----
    def run(self, strategies=None, progress=True) -> pd.DataFrame:
        rows = []
        specs = []
        for s in strategies or self.cfg["strategies"]:
            p = plan(s)
            for run, drop, opts in p["runs"]:
                specs.append((s, run, compile_rules(s, drop), p["exit"], opts))
        intr = [x for x in specs if x[0]["timeframe"] in INTRADAY]
        evt = [x for x in specs if x[0]["timeframe"] in EVENT]
        for k, day in enumerate(self.days):
            if progress and k % 250 == 0:
                print(f"[{self.ix}] {k}/{len(self.days)} {day} trades={len(rows)}", flush=True)
            if k == 0:
                continue
            b5 = self.g5.get(day)
            if intr and b5 is not None and len(b5) >= 20:
                got = self.P.get(day)
                if got is not None:
                    pr, exps, d1 = got
                    is_exp = bool(exps) and exps[0] == str(day)
                    for s, run, rules, ex, _ in intr:
                        if s.get("expiry_day_only") and not is_exp:
                            continue
                        sig = self.intraday_signal(s, rules, day, b5, is_exp)
                        if sig is not None:
                            self.intraday_trade(s, run, sig, pr, exps, d1, ex, rows)
            if k + 1 < len(self.days):
                for s, run, rules, ex, opts in evt:
                    self.event_trade(s, run, rules, k, ex, rows, opts)
        for s, run, rules, ex, _ in specs:
            if s["timeframe"] in SWING:
                self.swing_run(s, run, rules, ex, rows)
        t = pd.DataFrame(rows)
        t.attrs["sessions"] = [str(d) for d in self.days]
        return t


# ---------------- metrics + report ----------------
def boot(x, n=5000, seed=SEED):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 2:
        return (np.nan,) * 3
    m = x[np.random.default_rng(seed).integers(0, len(x), (n, len(x)))].mean(1)
    return tuple(np.percentile(m, [5, 50, 95]))


def metrics(g: pd.DataFrame, col: str, sessions) -> dict:
    if g.empty:
        return dict(n=0)
    g = g.sort_values("t_out")
    x = g[col].to_numpy(float)
    eq = np.cumsum(x)
    win, loss = x[x > 0].sum(), -x[x < 0].sum()
    daily_ = g.groupby("exit_day")[col].sum().reindex(sorted(set(sessions)), fill_value=0.0).to_numpy(float)
    sd = daily_.std(ddof=1) if len(daily_) > 1 else np.nan
    b = boot(x)
    h1, h2 = x[(g.year < SPLIT).to_numpy()], x[(g.year >= SPLIT).to_numpy()]
    return dict(n=len(x), net=x.sum(), win=100 * (x > 0).mean(), pf=win / loss if loss > 0 else np.inf,
                dd=float(np.max(np.maximum.accumulate(np.r_[0, eq])[1:] - eq)),
                sharpe=daily_.mean() / sd * np.sqrt(252) if sd and sd > 0 else np.nan, mean=x.mean(), lo=b[0],
                hi=b[2], h1=h1.mean() if len(h1) else np.nan, h2=h2.mean() if len(h2) else np.nan)


def verdict(pooled: dict, per_ix: dict) -> str:
    if pooled.get("n", 0) < 30:
        return f"INCONCLUSIVE (n = {pooled.get('n', 0)} < 30)"
    ok = (pooled["lo"] > 0 and pooled["h1"] > 0 and pooled["h2"] > 0
          and all(s["mean"] > 0 for s in per_ix.values() if s.get("n", 0) >= 30))
    return "PASS (forward-paper candidate only)" if ok else "FAIL -> KILL"


def _f(v, fmt="{:+,.0f}"):
    return "-" if v is None or (isinstance(v, float) and not np.isfinite(v)) else fmt.format(v)


def report(t: pd.DataFrame, sessions: dict, cfg: dict) -> str:
    L = ["# H028 - option-buying strategy config: 10 strategies, comparison", "",
         "Pre-registered 15 Dec 2026 (results/atlas_v2/H028_prereg.md); config/atlas/option_buying_strategies.json, "
         "parsed as given. Option prices SEMI-SYNTHETIC (Black-Scholes on the real 1-minute index, bhavcopy IV per "
         "strike, IV known at entry), never executable. Lot of the era x qty_multiplier. Full Indian charges on every "
         "trade.",
         "- **CONFIG costs:** the config's 5 bps slippage per leg per side + Rs 20 / order brokerage + statutory charges.",
         "- **REALISTIC costs:** 0.5% per leg per side (the measured near-ATM spread) + the same charges. "
         "**The verdict uses REALISTIC.**",
         "- Sharpe = daily P&L over every session of the span (zeros included), mean / sd x sqrt(252). Max DD on the "
         "trade-ordered equity curve. Pooled = NIFTY + BANKNIFTY + SENSEX.", ""]
    hdr = ["| Strategy | Run | n | Net PnL | Win % | Profit factor | Max DD | Sharpe | Rs/trade (5..95% CI) | "
           "before / from 2023 |", "|---|---|---|---|---|---|---|---|---|---|"]
    allsess = sorted(set().union(*map(set, sessions.values()))) if sessions else []
    tabs = {"net_real": [], "net_cfg": []}
    verdicts, per_index = [], []
    for s in cfg["strategies"]:
        p = plan(s)
        lab = f"{s['id']} {s['name']}"
        if not p["runs"]:
            for col in tabs:
                tabs[col].append(f"| {lab} | {p['status']} | - | - | - | - | - | - | - | - |")
            verdicts.append(f"- **{s['id']}**: {p['status']}. No result.")
            continue
        for run, _, _ in p["runs"]:
            g = t[(t.strat == s["id"]) & (t.run == run)] if len(t) else t
            ixs = sorted(g.ix.unique()) if len(g) else []
            sess = sorted(set().union(*(set(sessions[i]) for i in ixs))) if ixs else allsess
            for col in tabs:
                m = metrics(g, col, sess)
                if not m.get("n"):
                    tabs[col].append(f"| {lab} | {run} | 0 | - | - | - | - | - | - | - |")
                    continue
                tabs[col].append(f"| {lab} | {run} | {m['n']} | {_f(m['net'])} | {m['win']:.0f}% | "
                                 f"{_f(m['pf'], '{:.2f}')} | {_f(m['dd'], '{:,.0f}')} | {_f(m['sharpe'], '{:+.2f}')} | "
                                 f"{_f(m['mean'])} ({_f(m['lo'])}..{_f(m['hi'])}) | {_f(m['h1'])} / {_f(m['h2'])} |")
            pooled = metrics(g, "net_real", sess)
            per = {i: metrics(g[g.ix == i], "net_real", sessions[i]) for i in ixs}
            for i, m in per.items():
                hed = int(g[g.ix == i].hedged.sum())
                per_index.append(f"| {s['id']} | {run} | {i} | {m['n']} | {_f(m['net'])} | {m['win']:.0f}% | "
                                 f"{_f(m['pf'], '{:.2f}')} | {_f(m['sharpe'], '{:+.2f}')} | {_f(m['mean'])} "
                                 f"({_f(m['lo'])}..{_f(m['hi'])}) | {hed} |")
            v = verdict(pooled, per)
            if run == "deviation":
                v += " - a DEVIATION (volume clauses dropped), not the strategy as written"
            if run.startswith("validation"):
                v = "VALIDATION (" + v + "): the primary PASS stands only if this also passes"
            if run.startswith("secondary"):
                v = "secondary reading, not a verdict (" + v + ")"
            verdicts.append(f"- **{s['id']} ({run})**: {v}. {p['status']}.")
    L += ["## Comparison - REALISTIC costs (0.5% per leg per side; the verdict basis)", "", *hdr, *tabs["net_real"], "",
          "## Comparison - CONFIG costs (5 bps per leg per side, as the config specifies)", "", *hdr, *tabs["net_cfg"],
          "", "## Per index (REALISTIC)", "",
          "| Strategy | Run | Index | n | Net PnL | Win % | PF | Sharpe | Rs/trade (CI) | debit-spread fallback |",
          "|---|---|---|---|---|---|---|---|---|---|", *per_index, "", "## Verdicts (pre-registered rule)", "",
          *verdicts, ""]
    if len(t):
        ex = t.groupby(["strat", "why"]).size().unstack(fill_value=0)
        L += ["## Exit reasons", "", "| Strategy | " + " | ".join(ex.columns) + " |",
              "|---|" + "---|" * len(ex.columns),
              *[f"| {k} | " + " | ".join(str(v) for v in r) + " |" for k, r in zip(ex.index, ex.to_numpy())], ""]
    L += ["## Limits", "",
          "- Volume clauses (STRAT_01, STRAT_04) cannot be tested on index bars; their rows are DEVIATIONS.",
          "- STRAT_05 uses only 12 Budget / election days: a sample far below 30. The event-day IV is anchored on the "
          "previous close, so the real post-event IV crush is NOT modelled: the straddle result is biased UP.",
          "- STRAT_06 / STRAT_07 need inputs the config never defines.",
          "- Black-Scholes repricing holds each strike's IV fixed through the day (no intraday smile / IV moves).", ""]
    return "\n".join(L)


def main(only=None, name="H028"):
    cfg = load_config()
    if only:
        cfg = dict(cfg, strategies=[s for s in cfg["strategies"] if s["id"] in only])
    parts, sessions = [], {}
    ivp, ev = _ivp_map(), _events()
    for ix in cfg["universe"]:
        try:
            eng = Engine(ix, cfg, ivp=ivp, events=ev)
        except FileNotFoundError:
            continue
        t = eng.run()
        sessions[ix] = t.attrs["sessions"]
        print(ix, len(t), flush=True)
        parts.append(t)
    t = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    RESULTS.mkdir(parents=True, exist_ok=True)
    t.to_csv(RESULTS / f"{name}_trades.csv.gz", index=False)
    md = report(t, sessions, cfg)
    (RESULTS / f"{name}.md").write_text(md + "\n")
    print(md)


if __name__ == "__main__":
    main()
