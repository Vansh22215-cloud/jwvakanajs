"""A6: live trend decision == research rule (trend_options.signal) on the SAME 5-min bars: side and index stop.
Synthetic UP / DOWN / no-trade days always; every real NIFTY day of the last year when data/ is decrypted (CI)."""
from datetime import date, datetime, time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from algo import live
from algo.atlas.research import trend_options as T

DATA = Path(__file__).resolve().parent.parent / "data" / "NIFTY_5minute.parquet"


def _live_decision(bars, day, monkeypatch, tmp_path):
    class K:
        def instruments(self):
            return pd.DataFrame([dict(name=n, expiry=day, strike=1.0, instrument_type="CE", tradingsymbol="Z")
                                 for n in ("NIFTY", "BANKNIFTY")])

        def candles(self, *a, **k):
            return bars

        def ltp(self, s):
            return {x: 100.0 for x in s}

    monkeypatch.setattr(live, "PAPER_F", tmp_path / f"p_{day}.json")
    monkeypatch.setattr(live, "now", lambda: datetime.combine(day, time(13, 45)))
    monkeypatch.setattr(live, "may_open", lambda: True)
    monkeypatch.setattr(live, "symbol", lambda *a: "NFO:X")
    monkeypatch.setattr(live, "tell", lambda *a, **k: None)
    monkeypatch.setattr(live, "lots_now", lambda: 1)
    monkeypatch.setattr(live, "brake", lambda: (False, ""))
    monkeypatch.setattr(live, "real_line", lambda *a, **k: ("", 0))
    import algo.atlas.live.smc_tag as S
    monkeypatch.setattr(S, "live_tag", lambda *a, **k: (0, False, ""))
    live.trend(K(), until=time(13, 30))                        # decision only; no watch loop
    t = [x for x in live.load_book() if x["index"] == "NIFTY"]
    return (t[0]["side"], t[0]["index_stop"]) if t else None


def _day(day, path):
    idx = pd.date_range(f"{day} 09:15", f"{day} 13:40", freq="5min")
    c = np.asarray(path, float)
    return pd.DataFrame(dict(open=np.r_[c[0], c[:-1]], high=c + 3, low=c - 3, close=c), index=idx)


@pytest.mark.parametrize("kind", ["up", "down", "flat"])
def test_synthetic_days_live_equals_rule(kind, monkeypatch, tmp_path):
    day = date(2026, 12, 15)
    n = len(pd.date_range("09:15", "13:40", freq="5min"))
    end = {"up": 1.018, "down": 0.982, "flat": 1.004}[kind]
    b = _day(day, 24000 * np.linspace(1, end, n))
    s = T.signal(b)
    got = _live_decision(b, day, monkeypatch, tmp_path)
    assert (got is None) == (s is None)
    if s:
        assert got[0] == s["side"] and got[1] == pytest.approx(s["idx_stop"])


@pytest.mark.skipif(not DATA.exists() or DATA.read_bytes()[:9] == b"NSECRYPT1", reason="data/ encrypted here")
def test_every_real_day_of_last_year_live_equals_rule(monkeypatch, tmp_path):
    m5 = pd.read_parquet(DATA)[["open", "high", "low", "close"]]
    days = sorted(set(m5.index.date))[-250:]
    fired = 0
    for d in days:
        b = m5[m5.index.date == d]
        b = b[b.index.time <= time(13, 40)]
        s = T.signal(b)
        got = _live_decision(b, d, monkeypatch, tmp_path)
        assert (got is None) == (s is None), d
        if s:
            fired += 1
            assert got[0] == s["side"] and got[1] == pytest.approx(s["idx_stop"]), d
    assert len(days) > 100
