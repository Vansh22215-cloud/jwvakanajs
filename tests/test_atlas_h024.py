"""H024 ORB / BTST: causal signal, stop/target mechanics, end to end on synthetic data, BTST on a hand-made chain."""
import numpy as np
import pandas as pd

from algo.atlas.research import h024 as H
from tests.test_atlas_h014 import day_bars, eod


def test_orb_signal_is_causal():
    m1, m5 = day_bars(drift=0.0002, seed=5)
    s = H.orb_signal(m5, 30)
    assert s and s["side"] == 1 and s["t_entry"].time() >= pd.Timestamp("09:50").time()
    m5b = m5.copy()
    m5b.loc[m5b.index >= s["t_entry"], ["open", "high", "low", "close"]] *= 0.9
    assert H.orb_signal(m5b, 30) == s


def test_buy_sim_stop_target():
    f = lambda v, n=6: np.full(n, float(v))
    p = dict(o=f(10), c=f(10), l=np.r_[10, 9, 6.5, 6, 6, 6], h=f(10))
    a = H.buy_sim(p, "l", "h", 10, "NSE", 0.3, 0.6, sp=0.0, cm=0.0)
    assert a["why"] == "stop" and abs(a["gross"] + 30) < 1e-9
    p2 = dict(o=f(10), c=f(10), l=f(10), h=np.r_[10, 12, 17, 10, 10, 10])
    b = H.buy_sim(p2, "l", "h", 10, "NSE", 0.3, 0.6, sp=0.0, cm=0.0)
    assert b["why"] == "target" and abs(b["gross"] - 60) < 1e-9
    c = H.buy_sim(p2, "l", "h", 10, "NSE", 0.3, None, sp=0.0, cm=0.0)
    assert c["why"] == "time" and c["gross"] == 0


def test_orb_end_to_end():
    days = pd.bdate_range("2026-01-05", periods=40)
    m1s, m5s, es = [], [], []
    exps = [str(d.date()) for i, d in enumerate(days) if i % 4 == 3]
    for i, d in enumerate(days):
        ds = str(d.date())
        m1, m5 = day_bars(ds, drift=0.00003 * (1 if i % 2 else -1), seed=i, S0=24000 + 5 * i)
        m1s.append(m1)
        m5s.append(m5)
        for e in exps:
            if 0 <= (pd.Timestamp(e) - d).days <= 10:
                es.append(eod(m1, ds, e))
    E = pd.concat(es)
    t = H.orb_run("NIFTY", data=(pd.concat(m1s), pd.concat(m5s)), months=lambda ym: E[E.day.str.startswith(ym)])
    assert len(t) and set(t.rng) <= {15, 30, 60} and t.flip.any() and (~t.flip).any()
    assert (t.net <= t.mid_gross + 1e-9).all()          # costs only subtract
    md = H.report(t, pd.DataFrame(), "test")
    assert "PRIMARY ORB-30" in md and "Verdict" in md


def test_btst_hand_chain():
    rows = []
    for day, px, op in (("2026-01-05", 100.0, 99.0), ("2026-01-06", 160.0, 120.0), ("2026-01-07", 150.0, 170.0),
                        ("2026-01-08", 150.0, 150.0)):
        for k, adj in ((24000, 0.0), (24100, -40.0)):
            rows.append(dict(day=day, expiry="2026-01-13", strike=float(k), type="CE", open=op + adj,
                             close=px + adj, contracts=10.0, value=np.nan, lot=65.0, qty=650.0))
    b = H.btst_run(pd.DataFrame(rows))
    hit = b[(b.day == "2026-01-06") & (b.target == 100) & (b.exit == "open")]
    assert len(hit) == 1 and hit.strike.iloc[0] == 24000
    r = hit.iloc[0]
    E, X = 160 + 1.6, 170 - 1.7
    assert abs(r.gross - (X - E) * 65) < 1e-6 and r.net < r.gross and r.net_stress < r.net
    assert not ((b.day == "2026-01-07")).any()          # 150 < 1.5 x 160: no signal
