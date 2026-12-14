"""Audit B10: an unreadable stock_alerts.json must stop the scan loudly, not resend today's alerts."""
import datetime as dt

import pandas as pd
import pytest

import algo.fnostocks as F
import algo.live as L
import algo.market_snap as MS


@pytest.fixture
def stubbed(monkeypatch, tmp_path):
    sent = []
    monkeypatch.setattr(L, "kite", lambda: object())
    monkeypatch.setattr(L, "now", lambda: dt.datetime(2026, 12, 14, 10, 0))
    monkeypatch.setattr(L, "tell", lambda *a, **k: sent.append(a[0] if a else k.get("text")))
    monkeypatch.setattr(F, "_nfo", lambda k: pd.DataFrame())
    monkeypatch.setattr(F, "_futures", lambda k, today, nfo: ({}, {}))
    monkeypatch.setattr(F, "_frames", lambda *a, **k: ({}, None))
    monkeypatch.setattr(F, "signals", lambda *a, **k: pd.DataFrame())
    monkeypatch.setattr(F, "ban_list", lambda: set())
    monkeypatch.setattr(F.ss, "sectors", lambda: {})
    monkeypatch.setattr(MS, "write", lambda *a, **k: None)
    monkeypatch.setattr(F, "ALERT_F", tmp_path / "stock_alerts.json")
    return sent


def test_corrupt_state_fails_loudly(stubbed):
    F.ALERT_F.write_text('{"2026-12-14": {"SBIN": ')            # truncated write / bad merge
    with pytest.raises(RuntimeError):
        F.live()
    assert any("paused" in m for m in stubbed)
    assert F.ALERT_F.read_text() == '{"2026-12-14": {"SBIN": '  # left for inspection, not overwritten


def test_missing_state_starts_empty(stubbed):
    F.live()
    assert '"2026-12-14"' in F.ALERT_F.read_text()
