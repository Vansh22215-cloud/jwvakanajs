"""Audit B14 measurement: gap-day continuation, cache vs missing members (synthetic)."""
import numpy as np
import pandas as pd

from algo.atlas.research import b14


def members(rng, sym, cont):
    days = pd.bdate_range("2024-01-01", periods=300)
    rows, pc = [], 100.0
    for d in days:
        gap = rng.choice([0.0, 0.01, -0.01])
        o = pc * (1 + gap)
        c = o * (1 + np.sign(gap) * cont + rng.normal(0, 0.002))
        rows.append(dict(symbol=sym, day=d.date(), open=o, high=max(o, c), low=min(o, c), close=c))
        pc = c
    return rows


def test_detects_missing_members_that_continue_less():
    rng = np.random.default_rng(0)
    M = pd.DataFrame(members(rng, "KEEP", 0.004) + members(rng, "GONE", -0.002))
    g = b14.gap_days(M, {"KEEP"})
    assert set(g.symbol) == {"KEEP", "GONE"} and (g.gap.abs() >= b14.GAP).all()
    p, lo, hi = b14.diff_ci(g)
    assert -0.7 < p < -0.5 and hi < 0                        # missing - cache = -0.2% - 0.4% = -0.6 pp
    assert "Number that matters" in b14.report(g)


def test_no_bias_when_groups_alike():
    rng = np.random.default_rng(1)
    M = pd.DataFrame(members(rng, "A", 0.002) + members(rng, "B", 0.002))
    p, lo, hi = b14.diff_ci(b14.gap_days(M, {"A"}))
    assert lo < 0 < hi
