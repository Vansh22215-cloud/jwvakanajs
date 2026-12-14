"""H026 rule mechanics: level flip timing, trigger, stop-first, and no look-ahead. Synthetic bars only."""
import numpy as np
import pandas as pd
import pytest

from algo.atlas.research import h026 as H


def _b30(highs, lows, closes, start="2026-12-07 09:15"):
    idx = []
    d = pd.Timestamp(start).normalize()
    while len(idx) < len(highs):
        idx += [t for t in pd.date_range(d + pd.Timedelta(hours=9, minutes=15), periods=13, freq="30min")]
        d += pd.Timedelta(days=1)
    idx = idx[:len(highs)]
    o = np.r_[closes[0], closes[:-1]]
    return pd.DataFrame(dict(open=o, high=highs, low=lows, close=closes), index=pd.DatetimeIndex(idx))


def test_swing_high_flips_to_support_only_after_close_above():
    h = np.array([100, 101, 105, 102, 101, 103, 107, 108, 104], float)
    l = h - 3
    c = np.array([99, 100, 103, 100, 100, 102, 106.5, 107, 103.5])
    lv = H.levels(_b30(h, l, c), zone=.5)
    sh = [x for x in lv if x["kind"] == 1 and x["level"] == 105.0][0]
    t = _b30(h, l, c).index
    assert sh["known"] == t[4] + pd.Timedelta(minutes=30)          # 2 bars after the swing close
    assert sh["on"] == t[6] + pd.Timedelta(minutes=30)             # first CLOSE above 105
    assert 105.0 not in H.active(lv, t[6], 1)                      # not usable inside the flip bar
    assert 105.0 in H.active(lv, t[7], 1)


def test_support_cancelled_by_close_below_zone():
    h = np.array([100, 101, 105, 102, 101, 103, 107, 104, 103], float)
    c = np.array([99, 100, 103, 100, 100, 102, 106, 104.0, 102])
    lv = H.levels(_b30(h, h - 3, c), zone=.5)
    sh = [x for x in lv if x["kind"] == 1 and x["level"] == 105.0][0]
    assert sh["off"] is not None and sh["off"] > sh["on"]


def _day(ret_low=84098.0, trig_break=True):
    """14 Dec-like SENSEX day: support 84150 from the past; red 5m bar into it; break of its high."""
    t5 = pd.date_range("2026-12-14 09:15", "2026-12-14 15:25", freq="5min")
    c = np.linspace(84600, 84200, len(t5))
    b5 = pd.DataFrame(dict(open=c + 10, high=c + 25, low=c - 25, close=c), index=t5)
    k = list(t5).index(pd.Timestamp("2026-12-14 12:20"))
    b5.iloc[k] = [84175.0, 84190.0, ret_low, 84140.0]                 # red, opens above 84150, holds the zone
    t1 = pd.date_range("2026-12-14 09:15", "2026-12-14 15:29", freq="1min")
    p = np.interp(np.arange(len(t1)), np.arange(len(t5)) * 5, c)
    m1 = pd.DataFrame(dict(open=p, high=p + 3, low=p - 3, close=p), index=t1)
    a = list(t1).index(pd.Timestamp("2026-12-14 12:25"))
    m1.iloc[a:a + 3] = [[84150, 84160, 84140, 84155]] * 3
    if trig_break:
        m1.iloc[a + 3] = [84160, 84200, 84158, 84195]                 # trades above the setup high 84190
    m1.iloc[a + 4:] = 84250.0
    lv = [dict(level=84150.0, kind=1, known=pd.Timestamp("2026-12-10 12:00"), on=pd.Timestamp("2026-12-11 10:00"),
               off=None, swing=pd.Timestamp("2026-12-09"))]
    return b5, m1, lv


def test_friend_pattern_triggers_ce_with_structural_stop():
    b5, m1, lv = _day()
    tr = H.find_trades(b5, m1, lv, atr=700.0)
    assert len(tr) == 1 and tr[0]["side"] == 1
    t = tr[0]
    assert t["t_entry"] == pd.Timestamp("2026-12-14 12:29")          # minute after the trigger minute
    assert t["stop"] == pytest.approx(min(84150 - 35, 84098) - 14)   # zone .05 ATR, buffer .02 ATR
    assert t["tgt"] > t["e_idx"]


def test_no_trigger_no_trade_and_stop_first():
    b5, m1, lv = _day(trig_break=False)
    m1.iloc[list(m1.index).index(pd.Timestamp("2026-12-14 12:28")):] = 84150.0
    assert H.find_trades(b5, m1, lv, atr=700.0) == []
    m = pd.DataFrame(dict(open=[100.0, 100], high=[111.0, 100], low=[89.0, 100], close=[100.0, 100]),
                     index=pd.date_range("2026-12-14 12:00", periods=2, freq="1min"))
    assert H.index_walk(m, m.index[0], 1, 90.0, 110.0)[2] == "stop"  # both in one minute -> stop


def test_lookahead_future_bars_do_not_change_the_trade():
    b5, m1, lv = _day()
    ref = H.find_trades(b5, m1, lv, atr=700.0)[0]
    m1b = m1.copy()
    m1b.loc[m1b.index > ref["t_entry"], ["open", "high", "low", "close"]] = 90000.0
    b5b = b5.copy()
    b5b.loc[b5b.index > pd.Timestamp("2026-12-14 12:30"), ["open", "high", "low", "close"]] = 90000.0
    got = H.find_trades(b5b, m1b, lv, atr=700.0)[0]
    for k in ("side", "t_entry", "e_idx", "stop", "level"):
        assert got[k] == ref[k]


def test_option_pnl_costs_and_missing_iv():
    class Pr:
        def price(self, exp, k, ty, S, t):
            return None if S < 0 else max(S - k, 0) + 50.0
    r = H.opt_pnl(Pr(), "2026-12-17", 84200, "CE", 20, "BSE", None, 84200, None, 84400)
    assert r["mid_gross"] == pytest.approx(200 * 20) and r["net"] < r["gross"] < r["mid_gross"]
    assert H.opt_pnl(Pr(), "x", 1, "CE", 20, "BSE", None, -1, None, 2) is None
