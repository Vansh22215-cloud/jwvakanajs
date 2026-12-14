"""Audit B07: the live 'expiry today or next trading day' check must skip NSE holidays, not only weekends."""
from datetime import date

import algo.live as L


def test_friday_before_monday_holiday_reaches_tuesday_expiry():
    # Mon 26 Jan 2026 = Republic Day: on Fri 23 Jan the next trading day is Tue 27 Jan (the NIFTY expiry)
    assert L.next_trading_day(date(2026, 1, 23)) == date(2026, 1, 27)


def test_midweek_and_christmas_holidays():
    assert L.next_trading_day(date(2026, 3, 2)) == date(2026, 3, 4)      # Holi, Tue 3 Mar
    assert L.next_trading_day(date(2026, 12, 24)) == date(2026, 12, 28)  # Christmas Fri + weekend


def test_ordinary_days_unchanged():
    assert L.next_trading_day(date(2026, 12, 14)) == date(2026, 12, 15)
    assert L.next_trading_day(date(2026, 12, 11)) == date(2026, 12, 14)  # Fri -> Mon


def test_unlisted_year_falls_back_to_weekends(capsys):
    assert L.next_trading_day(date(2030, 1, 4)) == date(2030, 1, 7)
    assert "no NSE holiday list for 2030" in capsys.readouterr().out


def test_2026_list_is_weekdays_only():
    h = L.nse_holidays(2026)
    assert len(h) == 16 and all(d.weekday() < 5 for d in h)
