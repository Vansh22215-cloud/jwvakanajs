"""Audit P4 scaffold: algo/nifty/study.py (pre-registered event evaluation). Synthetic data only."""
import numpy as np
import pandas as pd
import pytest

from algo.nifty import context
from algo.nifty import study as S
from algo.nifty.sim import EXITS
from tests.test_nifty_engine import DROW, synthetic_day


def _cells(seed=0, train_mu=.5, val_mu=.3, test_mu=.4):
    rng = np.random.default_rng(seed)
    rows = []
    for per, n, mu in (("train", 120, train_mu), ("val", 30, val_mu), ("test", 50, test_mu)):
        for _ in range(n):
            r = dict(event="brk", side=1, entry_mode="next", period=per, tb="mid", state="MIXED", s15=1, dtrend=1.0,
                     gap=0.0, vixhi=False, expiry=False, nr7=False)
            r.update({f"r_{x}": mu + rng.normal(0, .4) for x in EXITS})
            rows.append(r)
    return pd.DataFrame(rows)


def test_happy_period_tstat_and_validated_cell():
    assert [S.period(y) for y in (2015, 2020, 2021, 2022, 2023)] == ["train", "train", "val", "val", "test"]
    assert S.tstat([1, 2, 3, 4]) == pytest.approx(2.5 / np.std([1, 2, 3, 4], ddof=1) * 2)
    C = S.evaluate(_cells())
    allc = C[(C.slice == "ALL") & (C.exit == "EOD")].iloc[0]
    assert allc.n_tr == 120 and allc.n_va == 30 and allc.n_te == 50
    assert allc.sel and allc.val_ok and allc.verdict == "VALIDATED"
    names = [s for s, _ in S.slices(_cells())]
    assert names[0] == "ALL" and "expiry=yes" in names and len(names) == len(set(names))


def test_edge_tstat_small_or_flat_and_quiet_day():
    assert S.tstat([]) == 0.0 and S.tstat([1.0, 2.0]) == 0.0 and S.tstat([3.0] * 10) == 0.0
    x = synthetic_day(1)
    flat = x.copy()
    flat[["open", "high", "low", "close"]] = 22000.0                 # nothing happens -> no events, no rows
    assert S._day((pd.Timestamp("2025-03-04"), DROW, flat, 0)) == []
    rows = S._day((pd.Timestamp("2025-03-04"), DROW, x, 0))
    assert all(r["entry_mode"] in ("next", "retrace") for r in rows)


def test_failure_thin_or_negative_cells_never_promoted_and_missing_data(tmp_path, monkeypatch):
    thin = _cells().groupby("period").head(10)                       # n_tr 10 < 80: never selected
    assert not S.evaluate(thin).sel.any()
    C = S.evaluate(_cells(test_mu=-.4))                              # survives train+val, fails on test
    v = C[C.val_ok].verdict
    assert len(v) and (v == "FAILED").all()
    monkeypatch.setattr(context, "DATA", tmp_path)
    with pytest.raises(FileNotFoundError):
        S.build(workers=1)


def test_lookahead_selection_uses_train_only():
    E = _cells()
    base = S.evaluate(E)
    E2 = E.copy()
    rng = np.random.default_rng(9)
    for x in EXITS:                                                  # scramble validation + test outcomes
        m = E2.period != "train"
        E2.loc[m, f"r_{x}"] = rng.permutation(E2.loc[m, f"r_{x}"].to_numpy()) * -3
    pert = S.evaluate(E2)
    assert (base.sel == pert.sel).all()                              # selection is blind to val/test data
    m = E2.period != "test"                                          # and val_ok is blind to test data
    E3 = E.copy()
    E3.loc[~m, [f"r_{x}" for x in EXITS]] = -5.0
    assert (S.evaluate(E3).val_ok == base.val_ok).all()


def test_happy_build_end_to_end_on_synthetic_days(tmp_path, monkeypatch):
    days = []
    for k, y in enumerate([2019, 2020, 2021, 2023, 2024]):
        x = synthetic_day(20 + k)
        ts = pd.Timestamp(f"{y}-03-04")
        x.index = ts + (x.index - x.index[0]) + pd.Timedelta(hours=9, minutes=15)
        days.append((ts, DROW, x))
    monkeypatch.setattr(S, "load_minutes", lambda: None)
    monkeypatch.setattr(S, "daily_table", lambda m: None)
    monkeypatch.setattr(S, "iter_days", lambda m, D: iter(days))
    monkeypatch.setattr(S, "RESULTS", tmp_path)
    monkeypatch.setattr(S, "CACHE", tmp_path / "events.parquet")
    E = S.build(workers=1)
    assert len(E) and set(E.period) <= {"train", "val", "test"} and (tmp_path / "events.parquet").exists()
    B = pd.read_parquet(tmp_path / "nifty_baseline.parquet")
    assert len(B) and all(f"r_{x}" in B for x in EXITS)
