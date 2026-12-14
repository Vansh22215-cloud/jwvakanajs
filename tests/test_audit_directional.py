"""Audit phase 4 scaffold: algo/directional.py (signal generator: happy / edge / failure / lookahead)."""
from datetime import time

import numpy as np
import pandas as pd
import pytest

from algo import directional as D


def _bars(ndays=30, seed=0, drift=0.0):
    rng = np.random.default_rng(seed)
    parts, px = [], 20000.0
    for d in pd.bdate_range("2024-01-01", periods=ndays):
        idx = pd.date_range(d + pd.Timedelta("09:15:00"), d + pd.Timedelta("15:25:00"), freq="5min")
        px *= 1 + rng.normal(0, 0.006)                                   # overnight gap
        c = px * np.exp(np.cumsum(rng.normal(drift, 0.0015, len(idx))))
        o = np.r_[px, c[:-1]]
        hi, lo = np.maximum(o, c) * 1.0005, np.minimum(o, c) * 0.9995
        parts.append(pd.DataFrame(dict(open=o, high=hi, low=lo, close=c, volume=1000.0, vix=14.0), index=idx))
        px = c[-1]
    df = pd.concat(parts)
    df["day"] = df.index.date
    return df


def _sig(trades):
    return sorted((t["day"], t["variant"], t["side"], t["t_in"]) for t in trades)


def test_happy_trades_have_costs_and_valid_fields(monkeypatch):
    df = _bars()
    monkeypatch.setattr(D, "load", lambda ix: df)
    tr = D.intraday_trades("NIFTY")
    assert tr and {t["strat"] for t in tr} <= {"orb", "gapfade", "gapgo", "topfade", "pmtrend", "lasthalf", "vwaprev"}
    for t in tr:
        assert t["t_out"] >= t["t_in"] and t["side"] in (1, -1) and t["t_in"].time() >= time(9, 15)
    assert D.cost_pts(20000) == pytest.approx(6.0)


def test_edge_short_days_are_skipped_and_empty_data(monkeypatch):
    df = _bars(3)
    short = df[~((df.day == df.day.iloc[0]) & (df.index.time > time(10, 0)))]      # day 1 has 10 bars only
    monkeypatch.setattr(D, "load", lambda ix: short)
    assert all(t["day"] != df.day.iloc[0] for t in D.intraday_trades("NIFTY"))
    monkeypatch.setattr(D, "load", lambda ix: df.iloc[:0])
    assert D.intraday_trades("NIFTY") == []


def test_failure_missing_column_raises(monkeypatch):
    monkeypatch.setattr(D, "load", lambda ix: _bars(2).drop(columns=["volume"]))
    with pytest.raises(KeyError):
        D.intraday_trades("NIFTY")


def test_lookahead_intraday_entries_unchanged_when_later_bars_change(monkeypatch):
    df = _bars(25, seed=3)
    monkeypatch.setattr(D, "load", lambda ix: df)
    base = D.intraday_trades("NIFTY")
    day = sorted(set(df.day))[15]
    cut = pd.Timestamp(f"{day} 12:00")
    pert = df.copy()
    m = pert.index > cut                                    # rest of that day AND every later day
    rng = np.random.default_rng(11)
    for k in ("open", "high", "low", "close"):
        pert.loc[m, k] = pert.loc[m, k].values * (1 + rng.normal(0, 0.01, m.sum()))
    pert.loc[m, "high"] = pert.loc[m, ["open", "high", "low", "close"]].max(axis=1)
    pert.loc[m, "low"] = pert.loc[m, ["open", "high", "low", "close"]].min(axis=1)
    monkeypatch.setattr(D, "load", lambda ix: pert)
    after = D.intraday_trades("NIFTY")
    known = lambda tr: _sig([t for t in tr if t["t_in"] <= cut])
    assert known(base) and known(base) == known(after)


def test_lookahead_daily_entries_and_walk_forward_choice(monkeypatch, tmp_path):
    rng = np.random.default_rng(5)
    idx = pd.bdate_range("2015-01-01", "2020-12-31")
    c = 8000 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, len(idx))))
    px = pd.DataFrame(dict(open=np.r_[c[0], c[:-1]], high=c * 1.005, low=c * 0.995, close=c), index=idx)
    vix = pd.DataFrame(dict(close=15 * np.exp(np.cumsum(rng.normal(0, 0.08, len(idx))))), index=idx)
    monkeypatch.setattr(D, "DATA", tmp_path)
    vix.to_parquet(tmp_path / "INDIAVIX_day.parquet")
    px.to_parquet(tmp_path / "NIFTY_day.parquet")
    base = D.daily_trades("NIFTY")
    k = 1000
    p2 = px.copy()
    p2.iloc[k:] = p2.iloc[k:].values * rng.uniform(0.8, 1.2, (len(idx) - k, 1))
    p2.to_parquet(tmp_path / "NIFTY_day.parquet")
    after = D.daily_trades("NIFTY")
    cutday = idx[k].date()
    ent = lambda tr: sorted((t["day"], t["variant"], t["side"]) for t in tr if t["day"] <= cutday)
    assert ent(base) and ent(base) == ent(after)

    t = pd.DataFrame(base)
    wf1 = D.walk_forward(t)
    t2 = t.copy()
    t2.loc[t2.year >= 2019, "pct"] = -t2.loc[t2.year >= 2019, "pct"] * 5          # change the future only
    wf2 = D.walk_forward(t2)
    pick = lambda w: w[w.year <= 2019][["strat", "year", "variant"]].reset_index(drop=True)
    pd.testing.assert_frame_equal(pick(wf1), pick(wf2))                          # 2019's choice used < 2019 only
