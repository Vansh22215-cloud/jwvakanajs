"""Audit phase 4 scaffold: algo/smile.py (IV round-trip, fit, ratio, walk-forward lookahead)."""
import json
from datetime import date

import numpy as np
import pandas as pd
import pytest

from algo import options as O
from algo import smile as S


def test_happy_implied_vol_round_trip():
    for call, k in ((True, 26200.0), (False, 25800.0)):
        p = O.bs(26000.0, k, S.T1 * 3, 0.14, call)
        assert S.implied_vol(p, 26000.0, k, S.T1 * 3, call) == pytest.approx(0.14, abs=1e-4)


def test_edge_price_at_or_below_intrinsic_has_no_iv():
    assert S.implied_vol(0.01, 26000.0, 26500.0, S.T1, True) is None
    assert S.implied_vol(200.0, 26200.0, 26000.0, S.T1, True) is None       # 200 < intrinsic 200 + 0.05


def test_fit_bins_median_and_empty():
    assert S.fit(pd.DataFrame(columns=["z", "ratio"])) == [1.0] * len(S.BINS)
    pts = pd.DataFrame(dict(z=[0.0, 0.01, -0.02, 1.0], ratio=[1.0, 1.2, 1.1, 2.0]))
    f = S.fit(pts)
    assert len(f) == len(S.BINS) and all(np.isfinite(f))
    assert f[list(S.BINS).index(-3.0)] == f[list(S.BINS).index(0.0)]   # filled flat beyond data


def test_failure_missing_table_file_gives_neutral_ratio(monkeypatch, tmp_path):
    monkeypatch.setattr(S, "SMILE_F", tmp_path / "none.json")
    S._CACHE.clear()
    assert np.allclose(S.ratio("NIFTY", 2025, "open", np.array([-1.0, 0.0, 2.0])), 1.0)
    S._CACHE.clear()


def _build(monkeypatch, tmp_path, pts):
    import algo.research as RS
    monkeypatch.setattr(S, "ROOT", tmp_path)
    (tmp_path / "results").mkdir(exist_ok=True)
    monkeypatch.setattr(S, "SMILE_F", tmp_path / "smile.json")
    monkeypatch.setattr(RS, "load", lambda ix: pd.DataFrame(dict(day=[date(2020, 1, 2)])), raising=False)
    monkeypatch.setattr(S.O, "expiry", lambda ix, d, days: d)
    monkeypatch.setattr(S, "points", lambda ix, df, days, exps: pts)
    return S.build()


def _pts(seed, years=range(2019, 2027)):
    rng = np.random.default_rng(seed)
    rows = [(y, w, z, 1 + rng.normal(0, 0.1)) for y in years for w in ("open", "close") for z in np.linspace(-3, 3, 25)]
    return pd.DataFrame(rows, columns=["year", "when", "z", "ratio"])


def test_lookahead_year_table_uses_only_earlier_years(monkeypatch, tmp_path):
    base = _pts(1)
    t1 = _build(monkeypatch, tmp_path, base)
    pert = base.copy()
    m = pert.year >= 2024
    pert.loc[m, "ratio"] = pert.loc[m, "ratio"].sample(frac=1, random_state=5).values * 3
    t2 = _build(monkeypatch, tmp_path, pert)
    for y in ("2020", "2021", "2022", "2023", "2024"):
        assert t1["NIFTY"][y] == t2["NIFTY"][y]                      # fitted on years < y only
    assert t1["NIFTY"]["2025"] != t2["NIFTY"]["2025"]                 # sanity: later tables do see 2024
    assert json.loads((tmp_path / "smile.json").read_text())["bins"] == S.BINS.tolist()
