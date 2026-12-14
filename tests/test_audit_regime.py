"""Audit phase 4 scaffold: algo/atlas/research/regime.py (happy / edge / failure / lookahead)."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from algo.atlas.research import regime as R


def _series(n=300, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2024-01-01", periods=n).date
    vix = pd.Series(12 + np.cumsum(rng.normal(0, 0.3, n)).clip(-4, 20), index=idx)
    nifty = pd.Series(20000 * np.exp(np.cumsum(rng.normal(0, 0.01, n))), index=idx)
    return vix, nifty


def test_happy_ivr_ivp_vrp_in_range_and_consistent():
    vix, nifty = _series()
    t = R.table(vix, nifty)
    ok = t.dropna()
    assert len(ok) >= 150
    assert ok.ivr.between(0, 100).all() and ok.ivp.between(0, 100).all()
    assert np.allclose(ok.vrp, ok.vix - ok.rv20)
    d = t.index[-1]                                   # ivr by hand on the last day
    w = vix.iloc[-252:]
    assert t.ivr.iloc[-1] == pytest.approx(100 * (w.iloc[-1] - w.min()) / (w.max() - w.min()))


def test_edge_short_history_gives_nan_not_garbage():
    vix, nifty = _series(30)
    t = R.table(vix, nifty)
    assert t.ivr.isna().all() and t.ivp.isna().all()     # < 120 days of VIX: no rank
    assert t.rv20.notna().sum() == 30 - 20
    assert R.tercile(pd.Series([1.0, 2.0])).isna().all()  # < 9 values: no terciles
    flat = R.tercile(pd.Series([5.0] * 9))                # constant input still splits 3/3/3
    assert flat.value_counts().tolist() == [3, 3, 3]


def test_edge_flat_vix_gives_nan_rank_not_divide_by_zero():
    vix, nifty = _series()
    t = R.table(pd.Series(15.0, index=vix.index), nifty)
    assert t.ivr.isna().all()


def test_failure_missing_data_file_raises(monkeypatch, tmp_path):
    monkeypatch.setattr(R, "DATA", tmp_path)
    with pytest.raises(Exception):
        R.daily_close("INDIAVIX")


def test_event_between_inclusive():
    assert R.event_between(date(2024, 6, 4), date(2024, 6, 4))
    assert not R.event_between(date(2024, 6, 5), date(2024, 7, 22))


def test_lookahead_future_values_do_not_change_past_rows():
    vix, nifty = _series()
    base = R.table(vix, nifty)
    cut = 200
    v2, n2 = vix.copy(), nifty.copy()
    rng = np.random.default_rng(7)
    v2.iloc[cut:] = rng.permutation(v2.iloc[cut:].values) * 3
    n2.iloc[cut:] = rng.permutation(n2.iloc[cut:].values) * 0.5
    pert = R.table(v2, n2)
    pd.testing.assert_frame_equal(base.iloc[:cut], pert.iloc[:cut])
