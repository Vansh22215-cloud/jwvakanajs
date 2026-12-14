"""H033 mechanics on a synthetic stock bhavcopy: vectorised IV, ATM table, signals, guards, exits, cluster CI."""
import numpy as np
import pandas as pd
import pytest

from algo.atlas.research import h033 as H

R = 0.065


def test_vec_iv_matches_scalar():
    S, K, T = np.array([100.0, 100, 2500]), np.array([100.0, 110, 2400]), np.array([0.1, 0.12, 0.08])
    cp = np.array([1, -1, 1])
    px = H.bs(S, K, T, np.array([0.2, 0.35, 0.5]), R, cp)
    iv = H.vec_iv(px, S, K, T, R, cp)
    assert np.allclose(iv, [0.2, 0.35, 0.5], atol=1e-4)
    assert np.isnan(H.vec_iv(np.array([0.0]), np.array([100.0]), np.array([90.0]), np.array([0.1]), R,
                             np.array([1]))).all()      # below intrinsic -> NaN


def synth(n_days=330, syms=("AAA", "BBB", "CCC"), vols=None, split=None, seed=2):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2021-01-01", periods=n_days)
    thu = [d for d in pd.bdate_range("2021-01-01", "2023-01-31") if d.weekday() == 3]
    monthly = sorted({max(g) for _, g in pd.Series(thu).groupby(pd.Series(thu).dt.strftime("%Y-%m"))})
    rows = []
    for j, sym in enumerate(syms):
        S = 1000.0 * (j + 1)
        for k, d in enumerate(days):
            S *= np.exp(rng.normal(0, 0.012))
            if split and sym == split[0] and k == split[1]:
                S /= 2
            vol = vols(k) if vols else 0.25
            for e in monthly:
                dte = (e - d).days
                if dte < 0 or dte > 95:
                    continue
                T = max(dte, 0.04) / 365
                F = S * np.exp(R * T)
                if e == [x for x in monthly if x >= d][0]:
                    rows.append((str(d.date()), "NSE", "FUTSTK", sym, str(e.date()), 0.0, "FUT", F, F, 100, 1e7, 500))
                step = 10 * (j + 1)
                for K in np.arange(round(S / step) * step - 5 * step, round(S / step) * step + 6 * step, step):
                    for ty, cp in (("CE", 1), ("PE", -1)):
                        p = float(max(H.bs(np.array(S), np.array(K), np.array(T), np.array(vol), R, np.array(cp)), 0.05))
                        rows.append((str(d.date()), "NSE", "OPTSTK", sym, str(e.date()), float(K), ty, p, p, 5,
                                     5 * 500 * (K + p), 500))
    df = pd.DataFrame(rows, columns=["day", "exch", "instrument", "symbol", "expiry", "strike", "type", "close",
                                     "settle", "contracts", "value", "lot"])
    by = {ym: g for ym, g in df.groupby(df.day.str[:7])}
    return lambda ym: by.get(ym, pd.DataFrame())


def test_month_table_atm_and_spot():
    mf = synth(n_days=40, syms=("AAA",))
    spot, atm = H.month_tables(mf("2021-01"), R)
    assert len(spot) and len(atm)
    a = atm.iloc[-1]
    assert abs(a.strike - a.S) <= 10 and a.iv == pytest.approx(0.25, abs=0.01)
    d = (pd.Timestamp(a.expiry) - pd.Timestamp(a.day)).days
    assert 30 <= d <= 50 and a.lot == 500


def test_signal_fires_only_when_iv_cheap_and_end_to_end():
    vols = lambda k: 0.40 if k < 260 else 0.12      # IV collapses below realised (~19%) after a year
    mf = synth(vols=vols)
    t, drops = H.run(month_fn=mf, r=R)
    p, c = t[t.run == "primary"], t[t.run == "control"]
    assert len(c) > len(p) > 0
    assert (p.day >= str(pd.bdate_range("2021-01-01", periods=260)[-1].date())).all()     # only once IV is cheap
    assert (p.iv < p.hv20).all() and (p.ivpct <= 20).all()
    assert (pd.to_datetime(p.entry) > pd.to_datetime(p.day)).all()                      # fill at the NEXT close
    assert set(p.why) <= {"target", "time", "expiry"}
    for s in p.symbol.unique():                                  # one position per stock at a time
        g = p[p.symbol == s].sort_values("entry")
        assert (g.entry.iloc[1:].to_numpy() > g.exit_day.iloc[:-1].to_numpy()).all()
    assert (t.net_stress < t.net).all()
    md = H.report(t, drops)
    assert "Verdict H033" in md and "cluster" in md


def test_corporate_action_guard_drops_or_blocks():
    vols = lambda k: 0.40 if k < 260 else 0.12
    mf = synth(vols=vols, split=("AAA", 290))
    t, drops = H.run(month_fn=mf, r=R)
    p = t[(t.run == "primary") & (t.symbol == "AAA")]
    split_day = str(pd.bdate_range("2021-01-01", periods=330)[290].date())
    assert not ((p.entry <= split_day) & (p.exit_day >= split_day)).any()       # no trade spans the split
    assert not ((p.day > split_day) & (p.day <= str(pd.bdate_range("2021-01-01", periods=330)[309].date()))).any()


def test_cluster_boot_resamples_months():
    g = pd.DataFrame(dict(month=["a"] * 10 + ["b"] * 10, net=[100.0] * 10 + [-50.0] * 10))
    lo, med, hi = H.cluster_boot(g)
    assert lo == pytest.approx(-50.0) and hi == pytest.approx(100.0)
