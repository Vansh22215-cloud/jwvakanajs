"""Audit P4 scaffold: algo/nifty/report.py (engine evidence report). Synthetic events; no data files."""
import json

import numpy as np
import pandas as pd
import pytest

from algo.nifty import report as R
from algo.nifty import study as S
from algo.nifty.sim import EXITS
from tests.test_nifty_engine import DROW, synthetic_day


def _events(seed=0, periods=("train", "val", "test")):
    rng = np.random.default_rng(seed)
    rows = []
    for per in periods:
        for k in range(60):
            for mode in ("next", "retrace"):
                r = dict(day=pd.Timestamp("2020-01-01") + pd.Timedelta(days=k), event="brk" if k % 2 else "sweep",
                         side=1 if k % 3 else -1, entry_mode=mode, period=per, tb="mid", state="MIXED", s15=1,
                         dtrend=1.0, gap=0.0, vixhi=False, expiry=False, nr7=False, mv=.5, stopdist=.2,
                         R=40.0, mfe=rng.uniform(0, 3), stopped=bool(k % 4 == 0), gross_EOD=rng.normal(.1, .5))
                r.update({f"r_{x}": rng.normal(0, .5) for x in EXITS})
                r.update({f"p_{x}": rng.normal(0, 10) for x in EXITS})
                rows.append(r)
    return pd.DataFrame(rows)


def _states():
    return pd.DataFrame(dict(year=[2018] * 600 + [2024] * 600, state=["MIXED", "SIDEWAYS"] * 600,
                             prev=["SIDEWAYS", "MIXED"] * 600, fwd=np.linspace(-1, 1, 1200), frange=.5,
                             newext=False, toclose=.1))


def test_happy_full_report(tmp_path, monkeypatch):
    E = _events()
    monkeypatch.setattr(R, "RESULTS", tmp_path)
    monkeypatch.setattr(R, "state_study", _states)
    pd.DataFrame({**{f"r_{x}": [0.0] for x in EXITS}, "year": [2020]}).to_parquet(tmp_path / "nifty_baseline.parquet")
    R.report(E, S.evaluate(E))
    md = (tmp_path / "nifty_engine.md").read_text()
    assert "**VERDICT.**" in md and "| MIXED |" in md and "Random baseline" in md
    st = json.loads((tmp_path / "nifty_event_stats.json").read_text())
    assert set(st) == {"brk|1", "brk|-1", "sweep|1", "sweep|-1"}
    assert all(v["validated"] is False for v in st.values())      # noise must not be marked validated


def test_edge_event_stats_without_test_period(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "RESULTS", tmp_path)
    st = R.event_stats(_events(periods=("train",)))
    assert all(v["net_test"] is None and v["net_pts_test"] is None for v in st.values())
    assert R.tstat([5.0]) == 0.0


def test_edge_state_study_on_one_synthetic_day(monkeypatch):
    ts = pd.Timestamp("2025-03-04")
    monkeypatch.setattr(R, "load_minutes", lambda: None)
    monkeypatch.setattr(R, "daily_table", lambda m: None)
    monkeypatch.setattr(R, "iter_days", lambda m, D: iter([(ts, DROW, synthetic_day(1))]))
    out = R.state_study()
    assert list(out.columns) == ["year", "state", "prev", "fwd", "frange", "newext", "toclose"]
    assert len(out) and (out.year == 2025).all()


def test_failure_missing_baseline_raises_after_cells_written(tmp_path, monkeypatch):
    E = _events()
    monkeypatch.setattr(R, "RESULTS", tmp_path)
    with pytest.raises(FileNotFoundError):
        R.report(E, S.evaluate(E))
    assert (tmp_path / "nifty_cells.csv.gz").exists()             # partial output is left behind (documented)
    assert not (tmp_path / "nifty_engine.md").exists()
