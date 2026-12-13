"""H020 - buy the option vs SELL the opposite option for the same signal (pre-registration:
results/atlas_v2/H020_buy_vs_sell_prereg.md). Owner idea 12 Dec: bearish -> SELL CE instead of BUY PE.
Same entry (13:30 bar open), index stop (1-min close), 15:15 exit and net loss cap for every structure.
  python -m algo.atlas.research.h020 -> results/atlas_v2/H020_buy_vs_sell.md / H020_trades.csv.gz"""
from __future__ import annotations

from datetime import time

import numpy as np
import pandas as pd

from ...research import DATA
from .. import costs as C
from ..config import RESULTS
from . import trend_options as T
from .stockopt_vs_cash import lot_of

FUND = 25_271.35
CAP = 0.05 * FUND
STEP = 50
SPLIT = 2023
STRUCTS = ("B1", "S1", "S0", "SP")
NAME = {"B1": "BUY 1-ITM (live)", "S1": "SELL 1-ITM opposite", "S0": "SELL ATM opposite",
        "SP": "credit spread (sell ATM, buy 4 strikes out)"}
MARGIN = {"B1": "premium only", "S1": "~Rs 1-1.5 lakh (est.)", "S0": "~Rs 1-1.5 lakh (est.)", "SP": "~max loss (est.)"}


def legs(code: str, side: int, atm: float) -> list[tuple[float, str, int]]:
    """[(strike, type, +1 buy / -1 sell)]. side +1 bullish, -1 bearish."""
    own, opp = ("CE", "PE") if side > 0 else ("PE", "CE")
    return {"B1": [(atm - side * STEP, own, 1)],
            "S1": [(atm + side * STEP, opp, -1)],
            "S0": [(atm, opp, -1)],
            "SP": [(atm, opp, -1), (atm - side * 4 * STEP, opp, 1)],
            # H025 debit spreads: D1 buy 1-ITM / sell 1-OTM (2 strikes apart); D2 buy ATM / sell 4 strikes OTM
            "D1": [(atm - side * STEP, own, 1), (atm + side * STEP, own, -1)],
            "D2": [(atm, own, 1), (atm + side * 4 * STEP, own, -1)]}[code]


def _fill(p, sign, spread, opening):
    """Price paid/received: buys at the ask, sells at the bid (opening = entering the leg)."""
    buy = (sign > 0) == opening
    return p * (1 + spread) if buy else p * (1 - spread)


def trade_struct(ix, day, m1, sig, pr, exp, eod_row, spread=T.SPREAD, cost_mult=1.0, strike=None,
                 structs=STRUCTS) -> dict:
    side = sig["side"]
    lot, _ = lot_of(eod_row._asdict() if hasattr(eod_row, "_asdict") else eod_row)
    start = pd.Timestamp(sig.get("t_entry") or f"{day} 13:30")          # H025 ORB signals carry their own entry
    path = m1[(m1.index >= start) & (m1.index <= pd.Timestamp(f"{day} 15:14"))]
    if path.empty or not lot or not np.isfinite(lot):
        return dict(skip="no path or lot")
    t0, s0 = path.index[0], float(path["open"].iloc[0])
    atm = round(sig["c"] / STEP) * STEP
    out = dict(lot=lot, move=side * (float(path["close"].iloc[-1]) / s0 - 1) * 100, s0=s0)
    bars = list(path.itertuples())
    for code in structs:
        L = legs(code, side, atm)
        p0 = [pr.price(exp, k, ty, s0, t0) for k, ty, _ in L]
        if any(p is None for p in p0):
            out[f"net_{code}"] = np.nan
            continue
        ent = [_fill(p, sg, spread, True) for p, (_, _, sg) in zip(p0, L)]

        def net_at(S, t):
            ps = [pr.price(exp, k, ty, S, t) for k, ty, _ in L]
            if any(p is None for p in ps):
                return None, None
            g = ch = 0.0
            for p, e, (_, _, sg) in zip(ps, ent, L):
                x = _fill(p, sg, spread, False)
                g += sg * (x - e) * lot
                bv, sv = (e * lot, x * lot) if sg > 0 else (x * lot, e * lot)
                ch += C.charges("options", bv, sv, 2, T.EXCH[ix]) * cost_mult
            return g - ch, g
        res = {}
        for capped in (True, False):
            val, why = None, "15:15"
            for b in bars:
                t = b.Index
                if capped and t > t0:
                    na, _ = net_at(float(b.low if side > 0 else b.high), t)
                    if na is not None and na <= -CAP:
                        no, _ = net_at(float(b.open), t)
                        val, why = (no if no is not None and no < -CAP else -CAP), "loss_cap"
                        break
                if (side > 0 and b.close < sig["idx_stop"]) or (side < 0 and b.close > sig["idx_stop"]):
                    val, why = net_at(float(b.close), t)[0], "index_stop"
                    break
            if val is None and why == "15:15":
                val = net_at(float(bars[-1].close), bars[-1].Index)[0]
            res[capped] = (val, why)
        out[f"net_{code}"] = res[True][0] if res[True][0] is not None else np.nan
        out[f"why_{code}"] = res[True][1]
        out[f"nocap_{code}"] = res[False][0] if res[False][0] is not None else np.nan
        out[f"prem_{code}"] = sum(-sg * e * lot for e, (_, _, sg) in zip(ent, L))   # + credit received / - debit paid
    return out


def control_signal(b5):
    """Coin-flip direction at 13:30 (seeded by the date: no skill), with the live rule's stop formula."""
    b = b5[b5.index.time <= time(13, 25)]
    if len(b) < 40:
        return None
    d = b.index[0].date()
    side = 1 if np.random.default_rng(int(d.strftime("%Y%m%d"))).integers(0, 2) else -1
    c = float(b["close"].iloc[-1])
    vwap = float(((b["high"] + b["low"] + b["close"]) / 3).mean())
    stop = min(vwap, float(b["low"].tail(4).min())) if side > 0 else max(vwap, float(b["high"].tail(4).max()))
    return dict(side=side, c=c, vwap=vwap, move=c / float(b["open"].iloc[0]) - 1, idx_stop=stop)


def run(control=False, structs=STRUCTS, **kw) -> pd.DataFrame:
    from functools import partial
    old_t, old_s = T.trade, T.signal
    T.trade = partial(trade_struct, structs=structs)
    if control:
        T.signal = control_signal
    try:
        t = T.run(indices=("NIFTY",), **kw)
    finally:
        T.trade, T.signal = old_t, old_s
    t = t[t["skip"].isna()] if "skip" in t else t
    ok = t[[f"net_{c}" for c in structs]].notna().all(axis=1)
    return t[ok].sort_values("day").reset_index(drop=True)


def add_vix(t: pd.DataFrame) -> pd.DataFrame:
    try:
        v = pd.read_parquet(DATA / "INDIAVIX_minute.parquet")["close"]
        v = v[v.index.time <= time(13, 29)]
        last = v.groupby(v.index.date).last()
        t["vix"] = t["day"].map(lambda d: last.get(pd.Timestamp(d).date(), np.nan))
    except Exception:
        t["vix"] = np.nan
    return t


def boot(x, n=5000, seed=20):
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
    b = boot(x)
    return f"{np.mean(x):+,.0f} ({b[0]:+,.0f}..{b[2]:+,.0f})" if len(x) > 1 else "-"


def block(t: pd.DataFrame, s: pd.DataFrame, title: str) -> list[str]:
    L = [f"### {title}", "", "| Signal side | Structure | n | Rs/trade (5..95% CI) | total | win % | max DD | worst | "
         "avg premium (+credit/-debit) | margin | minus BUY leg, paired (CI) | 2019-22 / 2023-26 diff | stress diff | "
         "no-cap Rs/trade |", "|" + "---|" * 14]
    for sd, lab in ((-1, "BEARISH"), (1, "BULLISH")):
        g, gs = t[t.side == sd], s[s.side == sd]
        if len(g) < 2:
            continue
        for c in STRUCTS:
            x = g[f"net_{c}"].to_numpy(float)
            d = x - g["net_B1"].to_numpy(float)
            h1, h2 = d[(g.year < SPLIT).to_numpy()], d[(g.year >= SPLIT).to_numpy()]
            ds = (gs[f"net_{c}"] - gs["net_B1"]).to_numpy(float)
            L.append(f"| {lab} | {NAME[c]} | {len(x)} | {ci(x)} | {x.sum():+,.0f} | {100 * (x > 0).mean():.0f} | "
                     f"{max_dd(x):,.0f} | {x.min():+,.0f} | {g[f'prem_{c}'].mean():+,.0f} | {MARGIN[c]} | "
                     + ("-" if c == "B1" else ci(d)) + " | "
                     + ("-" if c == "B1" else f"{np.nanmean(h1) if len(h1) else np.nan:+,.0f} / "
                        f"{np.nanmean(h2) if len(h2) else np.nan:+,.0f}") + " | "
                     + ("-" if c == "B1" else f"{np.nanmean(ds):+,.0f}") + f" | {g[f'nocap_{c}'].mean():+,.0f} |")
    own = np.where(t.side > 0, t.net_B1, t.net_S1)
    L += ["", f"Owner's book (BUY CE on bullish + SELL CE on bearish) vs live book (buy CE / buy PE), n = {len(t)}: "
          f"{ci(own)} vs {ci(t.net_B1.to_numpy(float))}; paired {ci(own - t.net_B1.to_numpy(float))}; total "
          f"{own.sum():+,.0f} vs {t.net_B1.sum():+,.0f}; max DD {max_dd(own):,.0f} vs {max_dd(t.net_B1):,.0f}.", ""]
    return L


def when(t: pd.DataFrame, title: str) -> list[str]:
    t = t.copy()
    t["dteb"] = pd.cut(t.dte, [-1, 0, 1, 99], labels=["expiry day", "1 day", "2+ days"])
    t["moveb"] = pd.cut(t.move, [-99, 0, 0.3, 99], labels=["against", "0-0.3% with", ">0.3% with"])
    if t.vix.notna().sum() > 10:
        t["vixb"] = pd.qcut(t.vix, 3, labels=["low VIX", "mid VIX", "high VIX"])
    L = [f"### WHEN - {title}: SELL 1-ITM opposite minus BUY 1-ITM, Rs per trade (paired)", "",
         "| Split | Bucket | n | sell - buy (CI) | buy Rs/trade | sell Rs/trade | spread - buy |", "|---|---|---|---|---|---|---|"]
    for col, lab in (("dteb", "days to expiry"), ("vixb", "VIX at entry"), ("moveb", "index move after entry (afterwards)")):
        if col not in t:
            continue
        for k, g in t.groupby(col, observed=True):
            d = (g.net_S1 - g.net_B1).to_numpy(float)
            L.append(f"| {lab} | {k} | {len(g)} | {ci(d)} | {g.net_B1.mean():+,.0f} | {g.net_S1.mean():+,.0f} | "
                     f"{(g.net_SP - g.net_B1).mean():+,.0f} |")
    return L + [""]


def report(sets: dict, stress: dict, gate: str) -> str:
    L = ["# H020 - BUY the option or SELL the opposite one? (SEMI-SYNTHETIC prices; pre-registered)", "",
         f"NIFTY, 1 lot, nearest expiry, entry 13:30, index stop, 15:15 exit, net loss cap Rs {CAP:,.0f}, 0.5% spread "
         f"each side, full charges. Pricer gate: {gate}. IV is constant within the day (no vega P&L) - see prereg.", ""]
    for k, (t, title) in sets.items():
        L += block(t, stress[k], title) + when(t, title)
    return "\n".join(L)


def main():
    sets, stress = {}, {}
    for key, kw, title in (("live", dict(scope="live"), "LIVE H014 signals (expiry / pre-expiry days)"),
                           ("all", dict(scope="all"), "ALL-DAYS trend signals"),
                           ("ctrl", dict(scope="all", control=True), "CONTROL: coin-flip direction every day")):
        t = add_vix(run(**kw))
        sets[key] = (t, title)
        stress[key] = run(spread=2 * T.SPREAD, cost_mult=1.5, **kw)
        print(key, len(t), flush=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    pd.concat([t.assign(set=k) for k, (t, _) in sets.items()]).to_csv(RESULTS / "H020_trades.csv.gz", index=False)
    (RESULTS / "H020_buy_vs_sell.md").write_text(report(sets, stress, T.gate_index()))
    print((RESULTS / "H020_buy_vs_sell.md").read_text())


if __name__ == "__main__":
    main()
