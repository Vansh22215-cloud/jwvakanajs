"""Audit A5: a calendar hole or a stale calendar must not turn missing EOD days into 'holidays' silently."""
from datetime import date

import pandas as pd
import pytest

from algo.atlas.data import eod


def cal_file(tmp_path, days):
    f = tmp_path / "NIFTY_day.parquet"
    pd.DataFrame({"close": 1.0}, index=pd.DatetimeIndex(pd.to_datetime(days))).to_parquet(f)
    return f


def test_gap_over_30_days_raises(tmp_path):
    f = cal_file(tmp_path, ["2026-01-02", "2026-03-10"])
    with pytest.raises(eod.CalendarError, match="gap"):
        eod.trading_days(f)


def test_normal_calendar_passes_and_staleness_is_checked(tmp_path):
    f = cal_file(tmp_path, pd.bdate_range("2026-11-02", "2026-12-04"))
    assert len(eod.trading_days(f)) == 25
    assert eod.trading_days(f, max_age_days=7, today=date(2026, 12, 7))
    with pytest.raises(eod.CalendarError, match="days old"):
        eod.trading_days(f, max_age_days=7, today=date(2026, 12, 14))


def test_unreadable_calendar_is_none(tmp_path):
    assert eod.trading_days(tmp_path / "missing.parquet") is None


def fake_fetch(asked, empty_days=()):
    def fake(d, sleep=0.6, must=False):
        asked.append((d, must))
        if str(d) in empty_days:
            if must:
                raise eod.MissingFile(f"{d}: no file")
            return pd.DataFrame(columns=eod.COLS)
        return pd.DataFrame([dict(day=str(d), exch="NSE", instrument="OPTIDX", symbol="NIFTY", expiry="2026-12-29",
                                  strike=26000.0, type="CE", close=1.0)])
    return fake


def test_after_calendar_end_listed_weekdays_must_have_a_file(tmp_path, monkeypatch):
    asked = []
    # calendar ends Fri 4 Dec; Wed 9 Dec answers empty -> it is a listed trading day, so it is MISSING, not a holiday
    monkeypatch.setattr(eod, "fetch_day", fake_fetch(asked, empty_days={"2026-12-09"}))
    cal = set(pd.bdate_range("2026-12-01", "2026-12-04").date)
    r = eod.build_month("2026-12", tmp_path / "e.parquet", today=date(2026, 12, 14), cal=cal)
    assert r["missing_trading_days"] == ["2026-12-09"] and r["no_file_days"] == []
    assert (date(2026, 12, 9), True) in asked and (date(2026, 12, 14), False) in asked


def test_listed_holiday_is_skipped_and_today_not_required(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(eod, "fetch_day", fake_fetch(asked, empty_days={"2026-12-28"}))
    cal = set(pd.bdate_range("2026-12-01", "2026-12-18").date)
    r = eod.build_month("2026-12", tmp_path / "h.parquet", today=date(2026, 12, 28), cal=cal)
    assert date(2026, 12, 25) not in [d for d, _ in asked]                # Christmas: listed holiday, not fetched
    assert (date(2026, 12, 28), False) in asked                           # today: tried, not required
    assert r["missing_trading_days"] == [] and r["no_file_days"] == ["2026-12-28"]


def test_real_calendar_has_no_gap():
    if not eod.CALENDAR.exists() or eod.CALENDAR.read_bytes()[:9] == b"NSECRYPT1":
        pytest.skip("data/ is encrypted here - runs in CI")
    assert len(eod.trading_days()) > 1000
