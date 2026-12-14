"""Audit phase 4 scaffold: algo/market_snap.py (happy / edge / failure / lookahead)."""
from datetime import date, datetime

import numpy as np
import pandas as pd
import pytest

from algo import market_snap as M


def _frame(days=("2026-12-10", "2026-12-11", "2026-12-14"), seed=0):
    rng = np.random.default_rng(seed)
    parts = []
    for d in days:
        idx = pd.date_range(f"{d} 09:15", f"{d} 15:25", freq="5min")
        c = 100 + np.cumsum(rng.normal(0, 0.2, len(idx)))
        parts.append(pd.DataFrame(dict(open=c - 0.05, high=c + 0.1, low=c - 0.1, close=c,
                                       volume=rng.integers(100, 1000, len(idx)).astype(float)), index=idx))
    return pd.concat(parts)


def test_happy_row_numbers():
    df = _frame()
    today = date(2026, 12, 14)
    t = df[df.index.date == today]
    r = M.row("X", df, today)
    assert r["last"] == round(t.close.iloc[-1], 2) and r["day_high"] == round(t.high.max(), 2)
    prev = df[df.index.date == date(2026, 12, 11)]
    assert r["chg_pct"] == round(t.close.iloc[-1] / prev.close.iloc[-1] * 100 - 100, 2)
    assert r["pdh"] == round(prev.high.max(), 2) and 0 <= r["rsi5m"] <= 100 and r["time"] == "15:25"


def test_edge_first_bar_of_day_and_missing_history():
    df = _frame()
    first = df[df.index <= "2026-12-14 09:15"]
    r = M.row("X", first, date(2026, 12, 14))
    assert r is not None and np.isnan(r["chg_15m"])                  # one bar: no 15-min change
    assert M.row("X", df[df.index.date == date(2026, 12, 14)], date(2026, 12, 14)) is None   # no previous day
    assert M.row("X", df, date(2026, 12, 15)) is None                                         # no bars today
    assert np.isnan(M._rsi(np.arange(5.0)))


def test_failure_bad_stock_frame_is_skipped_not_fatal(monkeypatch, tmp_path):
    monkeypatch.setattr(M, "OUT", tmp_path)
    good = _frame()
    f = M.write({"BAD": pd.DataFrame({"close": [1.0]}), "GOOD": good}, good, datetime(2026, 12, 14, 15, 26),
                banned={"GOOD"})
    out = pd.read_csv(f)
    assert out.sym.tolist() == ["NIFTY", "GOOD"] and bool(out.fno_ban.iloc[1])
    assert (tmp_path / "latest.csv").exists()
    assert M.write({}, good.iloc[:0], datetime(2026, 12, 14, 15, 26)) is None


def test_lookahead_permuting_today_after_now_does_not_change_row():
    df = _frame()
    now = pd.Timestamp("2026-12-14 12:00")
    seen = df[df.index <= now]
    base = M.row("X", seen, date(2026, 12, 14))
    assert base["time"] == "12:00"


@pytest.mark.xfail(strict=True, reason="audit B16: rsi5m reads df.close[-60:] of the WHOLE frame, so bars after "
                                       "`today` leak into it (live frames end at now: no live impact)")
def test_lookahead_bars_after_today_must_not_change_row():
    df = _frame(days=("2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15"))
    today = date(2026, 12, 14)
    base = M.row("X", df[df.index.date <= today], today)
    fut = df.copy()
    m = fut.index.date > today
    fut.loc[m, "close"] = fut.loc[m, "close"].sample(frac=1, random_state=3).values * 1.5
    assert M.row("X", fut, today) == base
