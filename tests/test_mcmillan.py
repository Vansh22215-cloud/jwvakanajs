"""H029-H032 (McMillan) mechanics on a synthetic bhavcopy: loading, real-mark trades, next-close fills, rolls,
PCR signals, the four studies end to end."""
import numpy as np
import pandas as pd
import pytest

from algo.atlas.options import pricing as P
from algo.atlas.research import mcmillan as M

R = 0.065


def synth(days=380, vol=0.15, seed=5):
    rng = np.random.default_rng(seed)
    bd = pd.bdate_range("2021-01-01", periods=days)
    S = 15000 * np.exp(np.cumsum(rng.normal(0, 0.011, len(bd))))
    allx = pd.bdate_range("2021-01-01", "2023-03-31")
    thu = [d for d in allx if d.weekday() == 3]
    monthly = {max(g) for _, g in pd.Series(thu).groupby(pd.Series(thu).dt.strftime("%Y-%m"))}
    rows = []
    for d, s in zip(bd, S):
        for e in thu:
            dte = (e - d).days
            if dte < 0 or dte > 50 or (e not in monthly and dte > 14):
                continue
            T = P.t_years(pd.Timestamp(f"{d.date()} 15:30"), pd.Timestamp(f"{e.date()} 15:30"))
            ks = np.arange(round(s / 100) * 100 - 1500, round(s / 100) * 100 + 1501, 100.0)
            for ty, cp in (("CE", 1), ("PE", -1)):
                px = np.maximum(np.asarray(P.price(s, ks, T, vol, R, cp)), 0.05)
                for k, p_ in zip(ks, px):
                    rows.append((str(d.date()), "NSE", "OPTIDX", "NIFTY", str(e.date()), k, ty, p_, p_, 10, 1e6, 50))
            if e in monthly:
                f = s * (1 + 0.0004 * dte / 30)
                rows.append((str(d.date()), "NSE", "FUTIDX", "NIFTY", str(e.date()), 0.0, "FUT", f, f, 100, 1e7, 50))
        for ty in ("CE", "PE"):
            rows.append((str(d.date()), "NSE", "OPTSTK", "ABC", str(thu[0].date()), 100.0, ty, 1.0, 1.0,
                         int(rng.integers(50, 150)), 1e4, 100))
    df = pd.DataFrame(rows, columns=["day", "exch", "instrument", "symbol", "expiry", "strike", "type", "close",
                                     "settle", "contracts", "value", "lot"])
    spot = pd.Series(S, index=[d.date() for d in bd])
    return df, spot


@pytest.fixture(scope="module")
def data():
    df, spot = synth()
    by = {ym: g for ym, g in df.groupby(df.day.str[:7])}
    d = M.load_all(month_fn=lambda ym: by.get(ym, pd.DataFrame()), spots={"NIFTY": spot}, indices=("NIFTY",))
    return d, spot


def test_load_all(data):
    d, spot = data
    o = d["opt"]["NIFTY"]
    assert len(o) and (pd.to_datetime(o.expiry) >= pd.to_datetime(o.day)).all()
    assert len(d["fut"]["NIFTY"]) and set(d["fut"]["NIFTY"].columns) >= {"day", "expiry", "close"}
    assert len(d["epcr"]) == len(spot) and (d["epcr"] > 0).all()


def test_chain_atm_delta_and_next_close_fill(data):
    d, spot = data
    ch = M.Chain(d["opt"]["NIFTY"], R)
    days = M._days(spot, "NIFTY", None)
    exp = ch.monthly[2]
    day = M.entry_day(days, exp, 25, 45, 35)
    S = float(spot[pd.Timestamp(day).date()])
    assert abs(ch.atm(day, exp, S) - S) <= 50
    k = ch.delta_pick(day, exp, S, "CE", 0.25)
    assert k > S and ch.iv(day, exp, k, "CE", S) == pytest.approx(0.15, abs=0.01)
    s = {str(a): float(b) for a, b in spot.items()}
    fired = []
    tr = M.option_trade(ch, [(k, "CE", 1)], exp, day, days, s, "NSE",
                        lambda u, v, S_, info: fired.append(u) or ("x" if len(fired) == 1 else None))
    assert tr["exit_day"] == days[days.index(fired[0]) + 1]          # decided at a close, filled at the next
    assert tr["xs"][0] == ch.mark(tr["exit_day"], exp, k, "CE")
    hold = M.option_trade(ch, [(k, "CE", -1)], exp, day, days, s, "NSE", None)
    assert hold["settle"] and hold["exit_day"] == exp
    assert hold["xs"][0] == pytest.approx(max(0.0, s[exp] - k))
    g, chg = hold["cost"](1.0, 1.0, 50)
    g2, chg2 = hold["cost"](2.0, 1.5, 50)
    assert g2 < g and chg2 > chg > 0


def test_futures_roll_and_pcr_signals(data):
    d, spot = data
    days = M._days(spot, "NIFTY", None)
    F = M.Futures(d["fut"]["NIFTY"], days)
    e = F.front(days[5])
    i = days.index(F.prev[e])
    t = M.fut_trade(F, 1, days[i - 3], 20)
    assert t["rolls"] >= 1 and np.isfinite(t["net"]) and t["net_stress"] < t["net"]
    r = pd.Series(np.r_[np.full(300, 1.0), np.linspace(1, 2, 20), np.linspace(2, 1.5, 20)],
                  index=[f"d{i:04d}" for i in range(340)])
    sg = M.pcr_signals(r + np.random.default_rng(0).normal(0, 0.001, 340))
    assert (sg.iloc[:271] == 0).all()                       # MA21 + 252-session window warm-up
    assert (sg.iloc[321:] == 1).any() and not (sg.iloc[315:] == -1).any()     # peak pessimism, then the turn = BUY
    assert not (sg.iloc[300:321] == 1).any()                # no BUY while the ratio is still rising


def test_studies_end_to_end(data):
    d, spot = data
    ch = M.Chain(d["opt"]["NIFTY"], R)
    days = M._days(spot, "NIFTY", d["opt"]["NIFTY"].day.max())
    F = M.Futures(d["fut"]["NIFTY"], days)
    ivp = {x: (10.0 if k % 3 == 0 else 60.0) for k, x in enumerate(days)}
    t29 = M.h029("NIFTY", ch, spot, ivp, days)
    assert set(t29.run) >= {"unconditional"} and t29.net.notna().all()
    t31 = M.h031("NIFTY", ch, spot, days)
    assert set(t31.run) == {"primary_call", "secondary_put"} and set(t31.why) <= {"stop", "target", "time", "expiry"}
    t32 = M.h032("NIFTY", ch, spot, F, days)
    assert len(t32) >= 8 and (t32.covered_net - t32.long_net - t32.net).abs().max() < 1e-6
    t30 = M.h030("NIFTY", F, M.pcr_signals(d["epcr"]), "equity_pcr")
    sess = {"NIFTY": days}
    for fn, t in ((M.report_h029, t29), (M.report_h031, t31), (M.report_h032, t32)):
        md = fn(t, sess)
        assert "Verdict" in md and "Sharpe" in md
    assert "Verdict" in M.report_h030(t30 if len(t30) else pd.DataFrame(
        columns=["run", "ix", "net", "net_stress", "exit_day", "year", "why", "side", "ctl"]), sess)


def test_option_charges_are_on_rupee_values_not_per_unit_times_lot(data):
    """Regression: flat Rs 20 / order brokerage must not be multiplied by the lot size."""
    d, spot = data
    ch = M.Chain(d["opt"]["NIFTY"], R)
    days = M._days(spot, "NIFTY", None)
    exp = ch.monthly[2]
    day = M.entry_day(days, exp, 25, 45, 35)
    S = float(spot[pd.Timestamp(day).date()])
    k = ch.delta_pick(day, exp, S, "CE", 0.25)
    s = {str(a): float(b) for a, b in spot.items()}
    tr = M.option_trade(ch, [(k, "CE", -1)], exp, day, days, s, "NSE", None)
    tr["legs"] = [(k, "CE", -1)]
    lot = 75.0
    p = M.priced(tr, lot)
    e, x = tr["p0"][0] - M.slip(tr["p0"][0]), tr["xs"][0]
    want = M.C.charges("options", x * lot, e * lot, 2, "NSE")
    assert p["charges"] == pytest.approx(want, rel=1e-9)
    assert p["charges"] < 20 * 2 + 0.01 * (e + x) * lot          # never Rs 20 x orders x lot
