"""H021 iron condor on EOD prices: hand-checked P&L path, take-profit / stop / expiry logic, end-to-end on a
synthetic Black-Scholes chain."""
from datetime import date

import numpy as np
import pandas as pd

from algo.atlas.options import pricing as P
from algo.atlas.research import h021 as H


def market(seed=0, vol=0.15):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2019-01-01", "2019-06-28")
    S = pd.Series(10000 * np.exp(np.cumsum(rng.normal(0, 0.008, len(days)))), index=days.date)
    exps = [d for d in days if d.weekday() == 3]
    rows = []
    for d in days:
        s = S[d.date()]
        for e in exps:
            if not (0 <= (e - d).days <= 50):
                continue
            T = P.t_years(pd.Timestamp(f"{d.date()} 15:30"), pd.Timestamp(f"{e.date()} 15:30"))
            for k in np.arange(round(s * 0.85 / 50) * 50, s * 1.15, 50):
                for ty, cp in (("CE", 1), ("PE", -1)):
                    px = float(P.price(s, k, T, vol, 0.065, cp)) if e != d else max(0.0, cp * (s - k))
                    rows.append(dict(day=str(d.date()), symbol="NIFTY", exch="NSE", expiry=str(e.date()), strike=float(k),
                                     type=ty, close=round(max(px, 0.05), 2), settle=round(max(px, 0.05), 2),
                                     contracts=10, value=np.nan, lot=50.0))
    E = pd.DataFrame(rows)
    return S, (lambda ym: E[E.day.str.startswith(ym)])


def test_entries_programs():
    days = [str(d.date()) for d in pd.bdate_range("2019-01-01", "2019-03-29")]
    e = H.entries(["2019-01-31", "2019-02-07", "2019-02-28"], days)
    assert ("WEEKLY", "2019-02-07", "2019-01-31") in e
    assert ("MONTHLY", "2019-02-28", "2019-01-24") in e and not any(p == "MONTHLY" and x == "2019-02-07" for p, x, _ in e)


def test_simulate_hand_case():
    q = {}
    from collections import namedtuple
    Rw = namedtuple("Rw", "close settle contracts")
    for d, (sc, lc) in {"2019-01-01": (100, 40), "2019-01-02": (45, 15), "2019-01-03": (10, 2)}.items():
        q[(d, 1000.0, "CE")] = Rw(sc, sc, 5)
        q[(d, 1100.0, "CE")] = Rw(lc, lc, 5)
    legs = [(1000, "CE", -1), (1100, "CE", 1)]
    spot = {date(2019, 1, 4): 900.0}
    r = H.simulate(q, legs, ["2019-01-01", "2019-01-02", "2019-01-03", "2019-01-04"], "2019-01-04", spot, 10, "NSE")
    credit = (100 - 1.0) - (40 + 0.5)                       # sell at bid, buy at ask
    assert abs(r["credit"] - credit * 10) < 1e-6
    # day 2: buy back 45.5, sell 14.5 -> profit 58.5 - 31 = 27.5 < 50% of 58.5; day 3: 58.5 - 9 = 49.5 -> take profit
    assert r[(2.0, "before_expiry")][:2] == ("2019-01-03", "take_profit")
    assert r[(2.0, "hold_expiry")][1] == "take_profit"


def test_end_to_end():
    S, months = market()
    reg = pd.DataFrame(dict(ivr=60.0, ivp=60.0, vrp=1.0, ret20=1.0), index=S.index)
    t = H.run("NIFTY", month_fn=months, spot=S, reg=reg)
    assert len(t) and set(t.prog) == {"WEEKLY", "MONTHLY"} and (t.credit > 0).all()
    assert t.net_stress.mean() < t.net.mean()           # (single trades can exit on other days under stress)
    md = H.report(t)
    assert "PRIMARY IC" in md and "Verdict" in md
