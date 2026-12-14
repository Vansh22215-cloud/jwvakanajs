from pathlib import Path

import pytest

_DATA = Path(__file__).resolve().parent.parent / "data"
_NEEDS_DATA = {"test_demand_scan_accepts_live_frame", "test_capture_and_reports_end_to_end",
               "test_scanner_runs_and_selects_at_most_n_a_day", "test_futures_book_takes_first_three_a_day_one_per_stock",
               "test_futures_book_handles_no_frames"}


def _encrypted():
    f = _DATA / "NIFTY_day.parquet"
    return f.exists() and f.read_bytes()[:9] == b"NSECRYPT1"


def pytest_collection_modifyitems(config, items):
    """data/ is encrypted in git (public repo); without CRYPT_KEY these tests cannot read the market data."""
    if _encrypted():
        skip = pytest.mark.skip(reason="data/ is encrypted here (no CRYPT_KEY) - runs in the workflows")
        for it in items:
            if it.name in _NEEDS_DATA:
                it.add_marker(skip)


# Audit B04/B11: these files lock the PRE-AUDIT semi-synthetic pricing (the method behind the original H014/H015/
# H019/H020/H025 verdicts). They run under ATLAS_ANCHOR=legacy; tests/test_audit_B04_anchor.py covers "entry".
_LEGACY_ANCHOR = {"test_atlas_h014", "test_atlas_h015", "test_atlas_h019", "test_atlas_h020", "test_atlas_h025"}


@pytest.fixture(autouse=True)
def _legacy_anchor(request, monkeypatch):
    if request.module.__name__.rsplit(".", 1)[-1] in _LEGACY_ANCHOR:
        from algo.atlas.research import trend_options
        monkeypatch.setattr(trend_options, "ANCHOR", "legacy")
