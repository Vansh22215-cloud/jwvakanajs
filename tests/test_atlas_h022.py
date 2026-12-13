"""H022 0DTE short premium: leg / basket stop mechanics on hand-made paths, end to end on synthetic expiry days."""
import numpy as np

from algo.atlas.research import h022 as H
import pandas as pd

from tests.test_atlas_h014 import day_bars, eod


def market(n=40):
    """Every 4th day is an expiry; each day's EOD lists all expiries within 10 days (as real bhavcopy does)."""
    days = pd.bdate_range("2026-01-05", periods=n)
    m1s, es = [], []
    exps = [str(d.date()) for i, d in enumerate(days) if i % 4 == 3]
    for i, d in enumerate(days):
        ds = str(d.date())
        m1, _ = day_bars(ds, drift=0.0, seed=i, S0=24000 + 5 * i)
        m1s.append(m1)
        for e in exps:
            if 0 <= (pd.Timestamp(e) - d).days <= 10:
                es.append(eod(m1, ds, e))
    E = pd.concat(es)
    return (pd.concat(m1s), None), (lambda ym: E[E.day.str.startswith(ym)])


def test_leg_stop_and_basket():
    flat = lambda v, n=10: np.full(n, float(v))
    paths = {(100, "CE"): dict(o=flat(10), h=np.r_[10, 10, 14, 14, 14, 14, 14, 14, 14, 14], l=flat(10), c=flat(14)),
             (100, "PE"): dict(o=flat(10), h=flat(10), l=flat(10), c=np.r_[flat(10, 9), 2.0])}
    legs = [(100, "CE", -1), (100, "PE", -1)]
    a = H.sim(paths, legs, 10, "NSE", "leg", 0.3, sp=0.0, cm=0.0)
    assert a["why"] == "leg_stop" and abs(a["gross"] - ((10 - 13) * 10 + (10 - 2) * 10)) < 1e-9   # CE out at 13
    b = H.sim(paths, legs, 10, "NSE", "basket", 0.1, sp=0.0, cm=0.0)
    assert b["why"] == "basket_stop" and abs(b["gross"] + 0.1 * 200) < 1e-9


def test_end_to_end():
    data, months = market()
    t = H.run("NIFTY", data=data, months=months)
    assert len(t) and set(t.struct) == {"SS", "SG", "IF", "IC"}
    assert (t[t.struct.isin(["IF", "IC"])].net > -1e9).all()
    md = H.report(t, [])
    assert "PRIMARY iron fly" in md and "Verdict" in md
