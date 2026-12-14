"""Audit P4 scaffold: algo/nifty/hod.py ('is the day's high/low already in?' model). Synthetic data only."""
import numpy as np
import pandas as pd
import pytest

from algo.nifty import context
from algo.nifty import hod as H
from algo.nifty.context import bars, features
from tests.test_nifty_engine import DROW, synthetic_day

TS = pd.Timestamp("2025-03-04")
LABEL_ONLY = {"y"}                                     # the label is future-defined by design; features must not be


def test_happy_rows_and_logit_separates_signal():
    rows = H.rows_for_day(TS, DROW, synthetic_day(1))
    assert rows and all(45 <= r["emin"] <= 315 for r in rows)
    assert {r["side"] for r in rows} == {1, -1} and set(H.FEATS) <= set(rows[0])
    hi = [r for r in rows if r["side"] > 0]
    assert all(r["y"] == float(r["ext"] == max(x["ext"] for x in hi)) for r in hi)
    rng = np.random.default_rng(0)
    X = rng.normal(size=(2000, 2))
    y = (X[:, 0] + .3 * rng.normal(size=2000) > 0).astype(float)
    w = H.fit_logit(X, y)
    p = H.predict(w, X)
    assert w[1] > 2 and abs(w[2]) < .5 and H.auc(p, y) > .95
    assert H.auc(np.array([.1, .2, .8, .9]), np.array([0., 0, 1, 1])) == 1.0


def test_edge_short_day_and_first_bar_give_no_rows():
    x = synthetic_day(2)
    assert H.rows_for_day(TS, DROW, x.iloc[:40]) == []           # before 10:00 (end < 45): no decision points
    assert H.rows_for_day(TS, DROW, x.iloc[:1]) == []
    w = H.fit_logit(np.ones((50, 1)), np.r_[np.zeros(25), np.ones(25)])   # constant feature: l2 keeps it solvable
    assert np.allclose(H.predict(w, np.ones((1, 1))), .5, atol=1e-3)


def test_failure_single_class_auc_and_missing_data(tmp_path, monkeypatch):
    with np.errstate(invalid="ignore", divide="ignore"):
        assert not np.isfinite(H.auc(np.array([.2, .7]), np.array([1., 1.])))   # undefined, not a fake score
    monkeypatch.setattr(context, "DATA", tmp_path)
    with pytest.raises(FileNotFoundError):
        H.main()


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_lookahead_features_known_at_close_unchanged_by_later_bars(seed):
    x = synthetic_day(seed)
    full = {(r["i"], r["side"]): r for r in H.rows_for_day(TS, DROW, x)}
    for cut in (120, 200):
        xc = x.iloc[:cut].copy()
        later = x.iloc[cut:].copy()
        later[["open", "high", "low", "close"]] += 400                     # violent future move
        part = H.rows_for_day(TS, DROW, pd.concat([xc, later]))
        F = features(bars(x, 5), DROW, 5)
        n_known = int((F["end"] <= cut).sum())
        for r in part:
            if r["i"] >= n_known:
                continue
            ref = full[(r["i"], r["side"])]
            for k in set(H.FEATS) | {"ext", "c", "catr"}:
                assert r[k] == pytest.approx(ref[k], nan_ok=True), (k, r["i"])


def test_happy_main_end_to_end_on_synthetic_years(tmp_path, monkeypatch):
    days = []
    for k, y in enumerate([2019, 2019, 2020, 2020, 2021, 2023, 2023, 2024, 2024]):
        x = synthetic_day(10 + k)
        ts = pd.Timestamp(f"{y}-03-0{4 + k % 3}")
        x.index = ts + (x.index - x.index[0]) + pd.Timedelta(hours=9, minutes=15)
        days.append((ts, DROW, x))
    monkeypatch.setattr(H, "load_minutes", lambda: None)
    monkeypatch.setattr(H, "daily_table", lambda m: None)
    monkeypatch.setattr(H, "iter_days", lambda m, D: iter(days))
    monkeypatch.setattr(H, "RESULTS", tmp_path)
    monkeypatch.setattr(H, "CFG", tmp_path / "model.json")
    H.main()
    md = (tmp_path / "nifty_hod.md").read_text()
    assert "AUC with price action" in md and "Chosen on 2015-20" in md
    assert "NOT evidence of an edge" in md                        # tiny sample is flagged, never promoted
    import json
    cfg = json.loads((tmp_path / "model.json").read_text())
    assert cfg["feats"] == H.FEATS and len(cfg["w"]) == len(H.FEATS) + 1
