"""Audit phase 4 scaffold: algo/download.py (fresh, incremental, Kite failure). Kite is mocked."""
from datetime import date

import pandas as pd
import pytest

from algo import download as D


def _bars(a, b):
    idx = pd.date_range(f"{a} 09:15", f"{b} 09:15", freq="D")
    return pd.DataFrame(dict(open=1.0, high=1.0, low=1.0, close=1.0, volume=0), index=idx)


class K:
    calls = []

    def __init__(self, *a, **k):
        pass

    def candles(self, token, iv, start, end):
        K.calls.append((token, iv, start))
        return _bars(start, start)


@pytest.fixture
def env(monkeypatch, tmp_path):
    K.calls = []
    monkeypatch.setattr(D, "DATA", tmp_path)
    monkeypatch.setattr(D, "Kite", K)
    monkeypatch.setattr(D, "login", lambda t: "tok")
    monkeypatch.setattr(D, "INDICES", {"NIFTY": 1})
    monkeypatch.setattr(D, "INTERVALS", ["day"])
    return tmp_path


def test_happy_fresh_download_starts_at_start_and_writes_readme(env):
    D.run("https://x/?request_token=abc&x=1")
    assert K.calls == [(1, "day", D.START)]
    assert (env / "NIFTY_day.parquet").exists() and "| NIFTY | day |" in (env / "README.md").read_text()


def test_edge_incremental_extends_from_last_date_and_dedups(env):
    _bars("2026-12-01", "2026-12-10").to_parquet(env / "NIFTY_day.parquet")
    D.run("abc")
    assert K.calls[0][2] == date(2026, 12, 11)
    df = pd.read_parquet(env / "NIFTY_day.parquet")
    assert df.index.is_unique and df.index.is_monotonic_increasing and len(df) == 11


def test_failure_kite_error_propagates_and_keeps_old_file(env, monkeypatch):
    old = _bars("2026-12-01", "2026-12-10")
    old.to_parquet(env / "NIFTY_day.parquet")

    def boom(self, *a):
        raise RuntimeError("Kite /instruments 403")

    monkeypatch.setattr(K, "candles", boom)
    with pytest.raises(RuntimeError):
        D.run("abc")
    assert len(pd.read_parquet(env / "NIFTY_day.parquet")) == len(old)
