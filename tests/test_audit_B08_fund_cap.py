"""Audit B08: the paper loss caps follow the fund at the start of the day (GOAL.md: 5% / 10% of the fund)."""
from algo import live


def test_caps_follow_fund(monkeypatch):
    monkeypatch.setattr(live, "fund_now", lambda before=None: 10_000.0)
    t, d = live.loss_caps("2026-12-20")
    assert round(t, 2) == 500.0 and round(d, 2) == 1_000.0          # was fixed at Rs 1,264 / Rs 2,527


def test_may_open_uses_fund_cap(monkeypatch):
    monkeypatch.setattr(live, "fund_now", lambda before=None: 10_000.0)
    monkeypatch.setattr(live, "day_pnl", lambda day=None: -1_100.0)  # under the old Rs 2,527, over 10% of Rs 10,000
    monkeypatch.setattr(live, "tell", lambda *a, **k: None)
    assert live.may_open() is False
    monkeypatch.setattr(live, "day_pnl", lambda day=None: -900.0)
    assert live.may_open() is True


def test_trade_cap_fixed_at_open():
    assert live.trade_cap({"cap": 700.0, "lots": 2}) == 700.0
    assert live.trade_cap({"lots": 2}) == 2 * live.MAX_LOSS_TRADE    # trades opened before the fix
