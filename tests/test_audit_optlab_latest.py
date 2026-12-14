"""Audit phase 4 scaffold: algo/optlab/latest.py (newest snapshot, ATM +-5, no data)."""
import pandas as pd

from algo.optlab import latest as L


def _q(path, snaps):
    rows = [dict(snap_id=s, index="NIFTY", expiry="2026-12-15", strike=26000 + 50 * m, type="CE", bid=1, ask=2,
                 mid=1.5, last_price=1.5, oi=10, volume=5, centre_spot=26000, lot=65, moneyness=m, junk=1)
            for s in snaps for m in range(-7, 8)]
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(path)


def test_happy_newest_day_newest_file_last_snap_atm5(monkeypatch, tmp_path):
    monkeypatch.setattr(L, "ROOT", tmp_path)
    _q(tmp_path / "data/options/quotes/2026-12-11/q_1.parquet", [1])
    _q(tmp_path / "data/options/quotes/2026-12-14/q_1.parquet", [5])
    _q(tmp_path / "data/options/quotes/2026-12-14/q_2.parquet", [7, 8])
    L.main()
    out = pd.read_csv(tmp_path / "results/market/options_latest.csv")
    assert set(out.snap_id) == {8} and len(out) == 11 and "junk" not in out.columns
    assert out.strike.is_monotonic_increasing


def test_edge_no_quotes_writes_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(L, "ROOT", tmp_path)
    L.main()
    (tmp_path / "data/options/quotes/2026-12-14").mkdir(parents=True)
    L.main()
    assert not (tmp_path / "results").exists()


def test_failure_missing_optional_columns_still_writes(monkeypatch, tmp_path):
    monkeypatch.setattr(L, "ROOT", tmp_path)
    p = tmp_path / "data/options/quotes/2026-12-14/q_1.parquet"
    p.parent.mkdir(parents=True)
    pd.DataFrame([dict(snap_id=1, index="NIFTY", strike=26000, type="PE", bid=1)]).to_parquet(p)
    L.main()
    assert list(pd.read_csv(tmp_path / "results/market/options_latest.csv").columns) == \
        ["snap_id", "index", "strike", "type", "bid"]
