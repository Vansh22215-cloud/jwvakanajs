"""H028 config backtester on synthetic data: rule parsing, plan statuses, costs, delta targeting, IV filter, CHoCH,
an end-to-end run and no look-ahead."""
from collections import namedtuple

import numpy as np
import pandas as pd
import pytest

from algo.atlas.options import pricing as P
from algo.atlas.research import h028 as H

Row = namedtuple("Row", "lot strike close contracts value")


def minutes(days=160, seed=3, vol=0.0005):
    rng = np.random.default_rng(seed)
    out, S = [], 20000.0
    for d in pd.bdate_range("2021-01-04", periods=days):
        idx = pd.date_range(f"{d.date()} 09:15", f"{d.date()} 15:29", freq="1min")
        c = S * np.exp(np.cumsum(rng.normal(0, vol, len(idx))))
        o = np.r_[S * np.exp(rng.normal(0, 0.003)), c[:-1]]
        out.append(pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.0002, "low": np.minimum(o, c) * 0.9998,
                                 "close": c}, index=idx))
        S = c[-1]
    m1 = pd.concat(out)
    m5 = m1.resample("5min").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    return m1, m5


class FakePr:
    r = 0.065

    def iv(self, exp, k, ty):
        return 0.15

    def contract(self, exp, k, ty):
        return Row(50, k, 1.0, 1, 1.0)

    def price(self, exp, k, ty, S, t):
        tau = P.t_years(t, pd.Timestamp(f"{exp} 15:30"))
        return float(P.price(S, float(k), tau, 0.15, self.r, 1 if ty == "CE" else -1))


class FakePricers:
    r = 0.065

    def __init__(self, m1):
        self.g1 = {d: g for d, g in m1.groupby(m1.index.date)}
        days = pd.bdate_range("2021-01-01", "2022-12-31")
        self.exps = [str(d.date()) for d in days if d.weekday() == 3]

    def get(self, day):
        if day not in self.g1:
            return None
        return FakePr(), [e for e in self.exps if e >= str(day)], self.g1[day]


def engine(data=None, ivp=40.0, events=()):
    m1, m5 = data or minutes()
    days = sorted(set(m1.index.date))
    iv = {d: (20.0 if k % 2 else 60.0) for k, d in enumerate(days)} if ivp == "alt" else {d: ivp for d in days}
    return H.Engine("NIFTY", H.load_config(), data=(m1, m5), ivp=iv, events=events,
                    pricers=FakePricers(m1))


def test_rule_evaluator():
    env = dict(close=np.array([1.0, 3.0, 5.0]), orb_high=2.0, flag=np.array([True, True, False]), x="BULLISH",
               __ema__=lambda n: np.array([0.0, 4.0, 4.0]))
    assert H.evaluate(H.parse("close > orb_high AND flag == True"), env).tolist() == [False, True, False]
    assert H.evaluate(H.parse("close > ema(20) OR x == 'BULLISH'"), env).tolist() == [True, True, True]
    assert H.evaluate(H.parse("close >= max(orb_high, ema(20))"), env).tolist() == [False, False, True]
    assert np.allclose(H.evaluate(H.parse("sma(close, 2)"), env)[1:], [2.0, 4.0])
    with pytest.raises(H.Untestable):
        H.evaluate(H.parse("volume > 1.5 * sma(volume, 20)"), env)
    with pytest.raises(ValueError):
        H.evaluate(H.parse("__import__('os')"), env)
    r = H.compile_rules(H.load_config()["strategies"][0], drop={"volume"})
    assert all("volume" not in H.names(c) for c in r["long_condition"][0]) and len(r["long_condition"][0]) == 2


def test_plan_statuses_and_exit_parsing():
    S = {s["id"]: s for s in H.load_config()["strategies"]}
    st = {k: H.plan(s) for k, s in S.items()}
    assert [r for r, _, _ in st["STRAT_01"]["runs"]] == ["deviation"] and [r for r, _, _ in st["STRAT_04"]["runs"]] == [
        "deviation"]
    bare = {k: {x: y for x, y in S[k].items() if x not in ("gap_model", "bias_model")} for k in ("STRAT_06", "STRAT_07")}
    assert not H.plan(bare["STRAT_06"])["runs"] and "expected_gap_move_pct" in H.plan(bare["STRAT_06"])["status"]
    assert not H.plan(bare["STRAT_07"])["runs"] and "directional_catalyst_bias" in H.plan(bare["STRAT_07"])["status"]
    assert [r for r, _, _ in st["STRAT_06"]["runs"]] == ["as_specified", "secondary_implied_move", "validation_close_iv"]
    assert [r for r, _, _ in st["STRAT_07"]["runs"]] == ["as_specified", "secondary_trend_only", "validation_close_iv"]
    for k in ("STRAT_02", "STRAT_03", "STRAT_05", "STRAT_08", "STRAT_09", "STRAT_10"):
        assert st[k]["runs"][0][0] == "as_specified", k
    e = {k: H.exit_plan(s) for k, s in S.items()}
    assert e["STRAT_01"]["take_profit_R"] == 2.0 and e["STRAT_01"]["trail_ema"] == 20
    assert e["STRAT_03"]["take_profit_R"] == 2.5 and e["STRAT_03"]["opposing_liquidity_pool"]
    assert e["STRAT_04"]["stop_loss_prem"] == 0.5 and e["STRAT_04"]["take_profit_prem"] == 2.0
    assert e["STRAT_04"]["partial_scale_out"]
    assert e["STRAT_05"]["stop_loss_prem"] == 0.3 and e["STRAT_05"]["take_profit_prem"] == 0.5
    assert e["STRAT_08"]["take_profit_width"] == 0.7 and e["STRAT_08"]["swing_stop"]
    assert e["STRAT_10"]["min_dte_exit"] == 2 and e["STRAT_10"]["underlying_reenters_consolidation_zone"]


def test_costs_order():
    legs = [(20000, "CE", 1)]
    a = H.settle(legs, [100.0], [110.0], 100.0, 110.0, 50, "NSE", 0.0005)
    b = H.settle(legs, [100.0], [110.0], 100.0, 110.0, 50, "NSE", 0.005)
    assert a["mid_gross"] == pytest.approx(500.0)
    assert b["net"] < a["net"] < a["mid_gross"]
    assert a["slippage"] == pytest.approx(0.0005 * 210 * 50)


def test_delta_pick_and_iv_filter():
    e = engine()
    pr = FakePr()
    t = pd.Timestamp("2021-01-05 10:00")
    k, v = e.pick(pr, "2021-01-07", 20000.0, t, "CE", 0.6)
    tau = P.t_years(t, pd.Timestamp("2021-01-07 15:30"))
    dl = lambda K: P.greeks(20000.0, K, tau, 0.15, pr.r, 1)["delta"]
    assert all(abs(dl(k) - 0.6) <= abs(dl(k + d) - 0.6) for d in (-50, 50))
    legs1, _, h1 = e.build(pr, "2021-01-07", [dict(action="BUY", option_type="CE_or_PE", target_delta=0.5)], -1,
                           20000.0, t, ivp=50.0)
    assert not h1 and len(legs1) == 1 and legs1[0][1] == "PE"
    legs2, _, h2 = e.build(pr, "2021-01-07", [dict(action="BUY", option_type="CE_or_PE", target_delta=0.5)], 1,
                           20000.0, t, ivp=90.0)
    assert h2 and len(legs2) == 2 and legs2[1][2] == -1 and legs2[1][0] > legs2[0][0]     # sell the higher CE


def test_choch_needs_a_prior_swing_and_a_close_beyond():
    hi = [10, 12, 15, 12, 11, 10, 9, 11, 13, 16, 14]
    lo = [8, 9, 12, 10, 9, 8, 4, 7, 9, 14, 12]
    cl = [9, 11, 14, 11, 10, 9, 6, 10, 12, 15.5, 13]
    b5 = pd.DataFrame(dict(high=hi, low=lo, close=cl, open=cl), index=pd.date_range("2021-01-05 09:15", periods=11,
                                                                                    freq="5min"))
    eb_l, _ = H.Engine.choch(b5, sup=5.0, res=99.0)
    assert eb_l[6] == 9                    # sweep at bar 6 (low 4 < 5, close 6 > 5); swing high 15 confirmed bar 4
    assert (eb_l[np.arange(11) != 6] == -1).all()


def test_end_to_end_runs_and_no_lookahead():
    m1, m5 = minutes()
    days = sorted(set(m1.index.date))
    ev = [days[40], days[90]]                     # the session before each has ivp = 20 (odd position)
    t = engine((m1, m5), ivp="alt", events=ev).run(progress=False)
    assert len(t) and set(t.strat) >= {"STRAT_01", "STRAT_02", "STRAT_03", "STRAT_04", "STRAT_05", "STRAT_08"}
    assert len(t[t.strat == "STRAT_05"]) == 2
    assert t[["net_cfg", "net_real", "mid_gross"]].notna().all().all()
    assert (pd.to_datetime(t.t_out) >= pd.to_datetime(t.t_in)).all()
    assert (t.net_real <= t.net_cfg + 1e-9).all()
    assert set(t[t.strat == "STRAT_01"].run) == {"deviation"}
    s6, s7 = t[t.strat == "STRAT_06"], t[t.strat == "STRAT_07"]
    assert set(s6.run) <= {"as_specified", "secondary_implied_move", "validation_close_iv"} and len(s6)
    assert set(s7.variant) <= {"STRAP_BULLISH", "STRIP_BEARISH"}
    for g in (s6, s7):                       # validation = the same decisions, only the pricing differs
        a = set(g[g.run == "as_specified"].t_in)
        assert set(g[g.run == "validation_close_iv"].t_in) <= a
    assert (s7[s7.variant == "STRAP_BULLISH"].legs.str.startswith("+2CE")).all()
    # one trade per intraday strategy per day
    intr = t[t.strat.isin(["STRAT_01", "STRAT_02", "STRAT_03", "STRAT_04"])]
    assert not intr.assign(d=intr.t_in.str[:10]).duplicated(["strat", "d"]).any()
    # later data cannot change earlier intraday trades
    cut = pd.Timestamp(days[100])
    t2 = engine((m1[m1.index < cut], m5[m5.index < cut]), ivp="alt", events=ev).run(progress=False)
    a = intr[pd.to_datetime(intr.t_out) < cut].reset_index(drop=True)
    b = t2[t2.strat.isin(intr.strat.unique())]
    b = b[pd.to_datetime(b.t_out) < cut].reset_index(drop=True)
    pd.testing.assert_frame_equal(a[["strat", "t_in", "t_out", "net_real"]], b[["strat", "t_in", "t_out", "net_real"]])


def test_report_has_all_metrics():
    m1, m5 = minutes()
    e = engine((m1, m5))
    t = e.run(progress=False)
    md = H.report(t, {"NIFTY": t.attrs["sessions"]}, H.load_config())
    for w in ("Net PnL", "Win %", "Profit factor", "Max DD", "Sharpe", "STRAT_06", "UNTESTABLE", "REALISTIC"):
        assert w in md


def test_gap_and_bias_models():
    m1, m5 = minutes()
    days = sorted(set(m1.index.date))
    e = engine((m1, m5), events=days[100:106])
    pr, k = FakePr(), 50
    t = pd.Timestamp(f"{days[k]} 15:00")
    gm = dict(atr_multiplier=1.0, atr_multiplier_catalyst=1.5, event_min_history=5, event_percentile=75)
    assert e.gap_pct(k, gm, {}, pr, "2021-04-01", 20000.0, t) == pytest.approx(e.atr_pct[days[k]])
    assert e.gap_pct(99, gm, {}, pr, "2021-06-03", 20000.0, t) == pytest.approx(1.5 * e.atr_pct[days[99]])
    prior = [e.event_gaps[d] for d in days[100:105]]                 # 5 earlier same-type events -> percentile
    assert e.gap_pct(104, gm, {}, pr, "2021-06-03", 20000.0, t) == pytest.approx(np.percentile(prior, 75))
    imp = e.gap_pct(k, gm, {"gap": "implied"}, pr, "2021-04-01", 20000.0, t)
    assert 0 < imp < 10
    bm = dict(lookback_days=5, min_return_pct_threshold=1.0, skew_threshold_vol_pts=1.5)
    c5 = float(e.daily.close.iloc[e.dpos[days[k - 5]]])
    assert e.bias(k, bm, {"bias": "trend"}, pr, "2021-04-01", c5 * 1.02, t) == "BULLISH"
    assert e.bias(k, bm, {"bias": "trend"}, pr, "2021-04-01", c5 * 0.98, t) == "BEARISH"
    assert e.bias(k, bm, {}, pr, "2021-04-01", c5 * 1.02, t) == "NEUTRAL"    # flat skew disagrees -> NEUTRAL
