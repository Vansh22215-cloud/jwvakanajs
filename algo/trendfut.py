"""AFTERNOON TREND ON INDEX FUTURES instead of options (owner, 6 Dec 2026).

Same signal as the live option rule (algo/live.py trend): at 13:30, using the completed 5-min candles 09:15-13:25,
  move = last close / day open - 1, VWAP = average typical price (index has no volume)
  BUY  if move >= x and close > VWAP      stop = min(VWAP, low of the last 4 candles)
  SELL if move <= -x and close < VWAP     stop = max(VWAP, high of the last 4 candles)
Entry at the 13:30 1-minute open; managed on 1-minute candles; exit variants below; else exit at 15:15.

Futures are priced with the SPOT index (no futures history here). The basis drifts ~2 pts in 1h45, ignored.
Costs per lot: Rs 20 x 2 orders, STT 0.05% of the sell value, NSE 0.00173%, SEBI, GST 18%, stamp 0.002% on the buy,
plus slippage 0.005% of price on a market fill and 0.01% on a stop fill (NIFTY ~1.3 / 2.6 pts).
Stops: a stop and a target inside the same minute count as the stop; a gap through the stop fills at the open.

Variants: x in {0.3, 0.6, 0.9, 1.2}% x days {all, dte<=1 (the live option days)} x exit
  live   stop or 15:15             T2  + book at 2R      be  + stop to entry after 1R      trail  + trail by R after 1R
Chosen on 2015-22 (n >= 100, by t), read once on 2023-26. Baseline: same days and time, random side, same stop
distance (20 seeds). Rupees are per LOT (NIFTY 65, BANKNIFTY 30).
  python -m algo.trendfut   -> results/trendfut.md, results/trendfut_trades.csv"""
import json
from datetime import time

import numpy as np
import pandas as pd

from . import options as O
from .research import DATA, RESULTS, load

THR = (0.003, 0.006, 0.009, 0.012)
EXITS = ("live", "T2", "be", "trail")
from .live import real_fund  # noqa: E402  audit B15: one source (config/fund.json); the old fallback was Rs 31,155
FUND = real_fund()
MAX_RISK = 0.05 * FUND
MARGIN_PCT = 0.12            # ESTIMATE of NSE SPAN + exposure for index futures (not fetched; check Kite margins)


def charges(entry, exit_, side, lot):
    buy, sell = (entry, exit_) if side > 0 else (exit_, entry)
    tb, ts = buy * lot, sell * lot
    brk = 40.0
    exch, sebi = 0.0000173 * (tb + ts), 0.000001 * (tb + ts)
    return brk + 0.0005 * ts + exch + sebi + 0.18 * (brk + exch + sebi) + 0.00002 * tb


def manage(side, entry, stop, o, h, l, c, exit_name, last):
    """o/h/l/c 1-min arrays from the entry minute; last = index of the 15:15 minute. Works in 'side space'
    (prices x side) so one code path serves BUY and SELL. Returns exit price, reason, index."""
    R = abs(entry - stop)
    e, s = side * entry, side * stop
    tgt = e + 2 * R if exit_name == "T2" else None
    best = e
    for j in range(len(c)):
        if j >= last:
            return o[j], "time", j
        op = side * o[j]
        lo, hi = (side * l[j], side * h[j]) if side > 0 else (side * h[j], side * l[j])
        if lo <= s:
            return side * min(s, op), "stop", j                 # gap through the stop -> fill at the open
        if tgt is not None and hi >= tgt:
            return side * max(tgt, op), "target", j
        best = max(best, hi)
        if best - e >= R:
            if exit_name == "be":
                s = max(s, e)
            elif exit_name == "trail":
                s = max(s, e, best - R)
    return c[-1], "time", len(c) - 1


def day_data(ix):
    d5 = load(ix)
    m = pd.read_parquet(DATA / f"{ix}_minute.parquet").sort_index()
    m = m[~m.index.duplicated()]
    m = m[(m.index.time >= time(13, 30)) & (m.index.time <= time(15, 29))]
    days = sorted(d5["day"].unique())
    mg = dict(list(m.groupby(m.index.date)))
    return d5, days, mg


def signals(ix, d5, days, mg):
    rows = []
    for d, b in d5.groupby("day"):
        b = b[b.index.time <= time(13, 25)]
        if len(b) < 50 or b.index[0].time() != time(9, 15) or b.index[-1].time() != time(13, 25) or d not in mg:
            continue
        mm = mg[d]
        if len(mm) < 100 or mm.index[0].time() != time(13, 30):
            continue
        o0, c = float(b.open.iloc[0]), float(b.close.iloc[-1])
        vwap = float(((b.high + b.low + b.close) / 3).mean())
        mv = c / o0 - 1
        e = O.expiry(ix, d, days)
        pos = days.index(d)
        dte = sum(1 for x in days[pos + 1:pos + 40] if x <= e)
        rows.append(dict(day=d, index=ix, move=mv, c=c, vwap=vwap, lo4=float(b.low.tail(4).min()),
                         hi4=float(b.high.tail(4).max()), dte=dte))
    return pd.DataFrame(rows)


def simulate(ix, S, mg, side_fn, stop_fn, exits=EXITS, tag=""):
    lot = O.LOT[ix]
    out = []
    for r in S.itertuples():
        side = side_fn(r)
        if not side:
            continue
        mm = mg[r.day]
        o, h, l, c = (mm[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        last = int(np.searchsorted(mm.index.time >= time(15, 15), True))
        slip = 0.00005 * o[0]
        entry = o[0] + side * slip
        stop = stop_fn(r, side, entry)
        if side * (entry - stop) <= 0:                       # opened beyond the stop
            continue
        risk_pts = abs(entry - stop)
        for ex in exits:
            px, why, j = manage(side, entry, stop, o, h, l, c, ex, last)
            px = px - side * (2 * slip if why == "stop" else slip)
            pnl = side * (px - entry) * lot - charges(entry, px, side, lot)
            out.append(dict(day=r.day, year=r.day.year, index=ix, tag=tag, exit=ex, side=side, move=r.move, dte=r.dte,
                            entry=entry, stop=stop, px_out=px, why=why, risk=risk_pts * lot, pnl=pnl,
                            R=pnl / (risk_pts * lot), notional=entry * lot))
    return out


def tstat(x):
    x = np.asarray(x, float)
    return x.mean() / x.std(ddof=1) * np.sqrt(len(x)) if len(x) > 2 and x.std() > 0 else np.nan


def per(y):
    return np.where(y <= 2022, "2015-22", "2023-26")


def main():
    T, B, sigs = [], [], {}
    for ix in ("NIFTY", "BANKNIFTY"):
        d5, days, mg = day_data(ix)
        S = signals(ix, d5, days, mg)
        sigs[ix] = len(S)
        stop_fn = lambda r, side, e: min(r.vwap, r.lo4) if side > 0 else max(r.vwap, r.hi4)
        for x in THR:
            sf = lambda r, x=x: 1 if (r.move >= x and r.c > r.vwap) else -1 if (r.move <= -x and r.c < r.vwap) else 0
            T += simulate(ix, S, mg, sf, stop_fn, tag=f"{x * 100:.1f}")
        # baseline: every day, random side, stop distance = this index's median live-rule stop distance (% of price)
        live = pd.DataFrame([t for t in T if t["index"] == ix and t["tag"] == "0.9" and t["exit"] == "live"])
        dist = float((live.risk / live.notional).median())
        for seed in range(20):
            rng = np.random.default_rng(seed)
            sides = dict(zip(S.day, rng.choice([-1, 1], len(S))))
            B += simulate(ix, S, mg, lambda r: sides[r.day], lambda r, side, e: e - side * dist * e,
                          exits=("live",), tag=f"rand{seed}")
        print(ix, len(S), "days", flush=True)
    T, B = pd.DataFrame(T), pd.DataFrame(B)
    T["per"], B["per"] = per(T.year), per(B.year)
    T.to_csv(RESULTS / "trendfut_trades.csv", index=False)
    report(T, B, sigs)


def table(T, keys):
    g = T.groupby(keys + ["per"]).pnl
    s = pd.DataFrame(dict(n=g.size(), avg=g.mean(), tot=g.sum(), t=g.apply(tstat), win=T.assign(w=T.pnl > 0).groupby(keys + ["per"]).w.mean()))
    return s.unstack("per")


def report(T, B, sigs):
    L = ["# Afternoon trend on INDEX FUTURES (algo/trendfut.py)", "",
         "Same 13:30 signal as the live option rule; futures priced with the spot index (basis drift ignored); full "
         "futures charges + slippage. Rupees per LOT (NIFTY 65, BANKNIFTY 30). 1-minute management, 2015-26.", "",
         f"Days with data: {sigs}.", ""]
    A = pd.concat([T.assign(days="all"), T[T.dte <= 1].assign(days="dte<=1")])
    s = table(A, ["index", "tag", "days", "exit"]).reset_index()
    s.columns = ["_".join(c).strip("_") if isinstance(c, tuple) else c for c in s.columns]
    # selection on 2015-22 only
    cand = s[s["n_2015-22"] >= 100].sort_values("t_2015-22", ascending=False)
    L += ["## 1. All variants (per index)", "",
          "| Index | Move | Days | Exit | n 15-22 | Avg 15-22 | t 15-22 | n 23-26 | Avg 23-26 | t 23-26 | Win 23-26 |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in s.sort_values(["index", "days", "tag", "exit"]).iterrows():
        L.append(f"| {r['index']} | {r['tag']}% | {r['days']} | {r['exit']} | {r['n_2015-22']:.0f} | {r['avg_2015-22']:+,.0f} | "
                 f"{r['t_2015-22']:+.1f} | {r['n_2023-26']:.0f} | {r['avg_2023-26']:+,.0f} | {r['t_2023-26']:+.1f} | "
                 f"{r['win_2023-26'] * 100:.0f}% |")
    # pooled (both indices) choice
    P = table(A, ["tag", "days", "exit"]).reset_index()
    P.columns = ["_".join(c).strip("_") if isinstance(c, tuple) else c for c in P.columns]
    P = P[P["n_2015-22"] >= 100].sort_values("t_2015-22", ascending=False)
    best = P.iloc[0]
    L += ["", "## 2. Chosen on 2015-22 only (both indices together, n >= 100, best t), then read on 2023-26", "",
          f"**Move {best['tag']}%, days {best['days']}, exit {best['exit']}**: 2015-22 {best['n_2015-22']:.0f} trades "
          f"{best['avg_2015-22']:+,.0f}/trade (t {best['t_2015-22']:+.1f}) -> 2023-26 {best['n_2023-26']:.0f} trades "
          f"{best['avg_2023-26']:+,.0f}/trade (t {best['t_2023-26']:+.1f}).", ""]
    sel = A[(A.tag == best["tag"]) & (A.days == best["days"]) & (A.exit == best["exit"])]
    yr = sel.groupby("year").pnl.agg(["size", "mean", "sum"])
    L += ["| Year | Trades | Avg | Total |", "|---|---|---|---|"] + \
         [f"| {y} | {r['size']:.0f} | {r['mean']:+,.0f} | {r['sum']:+,.0f} |" for y, r in yr.iterrows()]
    eq = sel.sort_values("day").pnl.cumsum()
    L += ["", f"Max drawdown (1 lot each index, chosen variant): {(eq - eq.cummax()).min():+,.0f}; "
          f"positive years {(yr['sum'] > 0).mean() * 100:.0f}%.", ""]
    # baseline
    bs = B.groupby(["index", "per"]).pnl.mean().unstack()
    L += ["## 3. Random baseline (every signal-eligible day, random side, same stop distance, 20 seeds)", "",
          "| Index | Avg 2015-22 | Avg 2023-26 |", "|---|---|---|"] + \
         [f"| {ix} | {r['2015-22']:+,.0f} | {r['2023-26']:+,.0f} |" for ix, r in bs.iterrows()]
    # live-equivalent vs options on the same days
    L += ["", "## 4. Live rule (0.9%, stop or 15:15) - futures vs the option trade on the SAME days (dte<=1)", ""]
    try:
        e = pd.read_csv(RESULTS / "exits_trades.csv", parse_dates=["t_in"])
        e = e[(e.strat == "trend") & (e.variant == "cap")]
        e["day"] = e.t_in.dt.date
        f = T[(T.tag == "0.9") & (T.exit == "live") & (T.dte <= 1)].copy()
        j = f.merge(e[["day", "index", "pnl"]].rename(columns={"pnl": "opt"}), on=["day", "index"])
        j["per"] = per(j.year)
        L += ["| Period | Same days | Futures avg | Option avg (model) | Futures total | Option total |",
              "|---|---|---|---|---|---|"]
        for p, g in j.groupby("per"):
            L.append(f"| {p} | {len(g)} | {g.pnl.mean():+,.0f} | {g.opt.mean():+,.0f} | {g.pnl.sum():+,.0f} | {g.opt.sum():+,.0f} |")
        L += ["", "Same comparison split by the size of the 13:30 move:", "",
              "| Move | Period | Days | Futures avg | Option avg (model) |", "|---|---|---|---|---|"]
        j["bucket"] = np.where(j.move.abs() >= 0.012, ">=1.2%", "0.9-1.2%")
        for (b, p), g in j.groupby(["bucket", "per"]):
            L.append(f"| {b} | {p} | {len(g)} | {g.pnl.mean():+,.0f} | {g.opt.mean():+,.0f} |")
    except FileNotFoundError:
        L.append("(exits_trades.csv missing)")
    # fit the fund
    lv = T[(T.tag == "0.9") & (T.exit == "live")]
    L += ["", "## 5. Does it fit the fund? (5% rule and margin)", "",
          f"Fund Rs {FUND:,.0f} -> max planned loss Rs {MAX_RISK:,.0f}/trade. Margin taken as {MARGIN_PCT * 100:.0f}% of "
          "contract value (ESTIMATE - check with Kite's margin calculator before any decision).", "",
          "| Index | Median planned loss/lot | Trades within 5% rule | Contract value now | Est. margin/lot |",
          "|---|---|---|---|---|"]
    for ix, g in lv.groupby("index"):
        now_val = float(pd.read_parquet(DATA / f"{ix}_day.parquet").close.iloc[-1]) * O.LOT[ix]
        L.append(f"| {ix} | {g.risk.median():,.0f} | {(g.risk <= MAX_RISK).mean() * 100:.0f}% | "
                 f"{now_val:,.0f} (latest close) | {now_val * MARGIN_PCT:,.0f} |")
    (RESULTS / "trendfut.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
