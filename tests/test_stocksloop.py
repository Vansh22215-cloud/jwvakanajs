"""Bar-close stock scan loop (owner order 12 Dec): timing, demand hook, and the history cache (same frames as a
full fetch, only today's candles re-fetched)."""
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

from algo import fnostocks as F
from algo import stocksloop as L

D = date(2026, 12, 14)


def test_slots_cover_10_15_to_12_30_after_each_close():
    s = L.slots(D)
    assert s[0] == datetime(2026, 12, 14, 10, 15, 20) and s[-1] == datetime(2026, 12, 14, 12, 30, 20)
    assert len(s) == 28 and all(b - a == timedelta(minutes=5) for a, b in zip(s, s[1:]))
    assert L.next_slot(datetime(2026, 12, 14, 11, 2)) == datetime(2026, 12, 14, 11, 5, 20)
    assert L.next_slot(datetime(2026, 12, 14, 12, 31)) is None


def test_run_scans_every_slot_and_demand_hourly():
    t = [datetime(2026, 12, 14, 10, 8)]
    clock = lambda: t[0]
    def sleep(x):
        t[0] += timedelta(seconds=x)
    scans, extra = [], []
    def scan():
        scans.append(t[0]); t[0] += timedelta(seconds=80)
    n = L.run(sleep=sleep, clock=clock, scan=scan, extra=lambda: extra.append(t[0]))
    assert n == 28 and len(scans) == 29                      # warm-up + 28 bar-close scans
    assert scans[1] == datetime(2026, 12, 14, 10, 15, 20)
    assert len(extra) == 3


def test_slow_scan_skips_to_next_future_slot():
    t = [datetime(2026, 12, 14, 12, 14)]
    def scan():
        t[0] += timedelta(seconds=400)
    n = L.run(sleep=lambda x: t.__setitem__(0, t[0] + timedelta(seconds=x)), clock=lambda: t[0], scan=scan,
              extra=lambda: None)
    assert n == 2                                             # 12:15:20 (ends 12:22) then 12:25:20; 12:30:20 missed


class FakeK:
    def __init__(self):
        idx = pd.date_range("2026-11-01 09:15", "2026-12-14 15:25", freq="5min")
        idx = idx[(idx.time >= pd.Timestamp("09:15").time()) & (idx.time <= pd.Timestamp("15:25").time())]
        px = np.linspace(100, 120, len(idx))
        self.df = pd.DataFrame({"open": px, "high": px + 1, "low": px - 1, "close": px, "volume": 1000}, index=idx)
        self.calls = []

    def candles(self, tok, interval, a, b):
        self.calls.append((tok, a, b))
        return self.df[(self.df.index.date >= a) & (self.df.index.date <= b)]


def test_cached_frames_equal_full_fetch(monkeypatch):
    monkeypatch.setattr(F, "universe", lambda k: {"AAA": 1, "BBB": 2})
    k, cache = FakeK(), {}
    cut = datetime(2026, 12, 14, 11, 0, 30)
    full, n1 = F._frames(k, D, cutoff=cut)
    F._frames(k, D, cutoff=cut - timedelta(minutes=30), cache=cache)
    k.calls.clear()
    again, n2 = F._frames(k, D, cutoff=cut, cache=cache)
    assert set(full) == set(again) == {"AAA", "BBB"}
    for s in full:
        pd.testing.assert_frame_equal(full[s], again[s])
        assert again[s].index[-1] == pd.Timestamp("2026-12-14 10:55")   # only complete bars
    assert all(a == b == D for tok, a, b in k.calls if tok != 256265)    # only today's candles re-fetched
    pd.testing.assert_frame_equal(n1, n2)


def test_save_also_saves_to_the_private_core(monkeypatch):
    """Stage 3 (16 Dec 2026): results are private, so the mid-run save must reach tools/core.sh save
    even when public git has nothing to commit."""
    calls = []

    class R:
        def __init__(self, rc=0, out=""):
            self.returncode, self.stdout = rc, out

    def fake(cmd, **kw):
        calls.append(cmd)
        return R(0, "core: saved 2 files" if "core.sh" in cmd else "")

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(L.subprocess, "run", fake)
    L.save("stocksloop 10:30")
    assert not any("git commit" in c for c in calls)              # nothing staged publicly
    assert any(c.startswith("bash tools/core.sh save") and "stocksloop 10:30" in c for c in calls)
