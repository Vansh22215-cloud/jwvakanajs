"""H027 mechanics on synthetic minute data: Kite-style bars, EMA timing, no look-ahead, trades, costs."""
import numpy as np
import pandas as pd

from algo.atlas.research import h027 as H


def minutes(days=420, drift=0.0, seed=7, regime=None):
    rng = np.random.default_rng(seed)
    out = []
    S = 20000.0
    for k, d in enumerate(pd.bdate_range("2020-01-01", periods=days)):
        idx = pd.date_range(f"{d.date()} 09:15", f"{d.date()} 15:29", freq="1min")
        mu = regime(k) if regime else drift
        r = mu + rng.normal(0, 0.0004, len(idx))
        c = S * np.exp(np.cumsum(r))
        o = np.r_[S, c[:-1]]
        out.append(pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c}, index=idx))
        S = c[-1]
    return pd.concat(out)


def test_kite_style_bars():
    m1 = minutes(days=3)
    h1, h4 = H.bars(m1, 60), H.bars(m1, 240)
    day = h1[h1.index.date == h1.index[0].date()]
    assert [t.strftime("%H:%M") for t in day.index] == ["09:15", "10:15", "11:15", "12:15", "13:15", "14:15", "15:15"]
    assert str(day.end.iloc[-1].time()) == "15:30:00"
    d4 = h4[h4.index.date == h4.index[0].date()]
    assert [str(x.time()) for x in d4.end] == ["13:15:00", "15:30:00"]


def test_no_lookahead_and_previous_day_signal():
    m1 = minutes(days=330, drift=0.00002)
    full = H.frame(m1)
    cut = pd.Timestamp(m1.index[-1].date()) + pd.Timedelta(hours=11, minutes=15)   # last day, mid-morning
    part = H.frame(m1[m1.index < cut])
    common = part.index[part.end <= cut]
    a, b = full.loc[common, ["s1", "s4", "sd"]], part.loc[common, ["s1", "s4", "sd"]]
    pd.testing.assert_frame_equal(a, b)                       # later data cannot change earlier signals
    d = H.daily(m1)
    sd = H.ema_sig(d.close).shift(1)
    last = full.index[-1]
    assert full.sd.iloc[-1] == sd.loc[pd.Timestamp(last.date())]


def test_uptrend_gives_long_trades_and_downtrend_short():
    up = H.run("NIFTY", data=minutes(days=520, regime=lambda k: 0.00002 if k < 300 else 0.00004))
    p = up[up["mode"] == "cross"]
    assert len(p) and (p.side > 0).mean() > 0.9
    dn = H.run("NIFTY", data=minutes(days=520, seed=8, regime=lambda k: -0.00002 if k < 300 else -0.00004))
    q = dn[dn["mode"] == "cross"]
    assert len(q) and (q.side < 0).mean() > 0.9


def test_costs_and_rolls():
    t0, t1 = pd.Timestamp("2026-01-20 10:15"), pd.Timestamp("2026-03-05 10:15")
    a = H.pnl("NIFTY", 1, 25000.0, 25500.0, t0, t1)
    assert a["rolls"] == 2 and abs(a["mid_gross"] - 500 * 65) < 1e-6
    assert a["net"] < a["mid_gross"] - a["charges"] + 1e-6 and a["charges"] > 0
    s = H.pnl("NIFTY", -1, 25000.0, 24500.0, t0, t0)
    assert s["rolls"] == 0 and s["net"] > 0
