"""Audit B13: paper option fills pay half a 0.5% spread + 1 tick each side (were at the last traded price)."""
from algo import live


def test_paper_fill_against_us():
    assert live.paper_fill(100.0, 1) == 100.30            # 100 * 1.0025 + 0.05
    assert live.paper_fill(100.0, -1) == 99.70
    assert live.paper_fill(0.05, -1) == 0.05             # never below one tick


def test_round_trip_costs_more_than_ltp():
    buy, sell = live.paper_fill(200.0, 1), live.paper_fill(200.0, -1)
    assert sell - buy < 0 and abs((buy - sell) - (200 * 0.005 + 0.10)) < 0.051
