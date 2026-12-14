"""A1: comp/claude.py must not turn a CORRUPT book / market file into 'full cash, no positions, empty chain'."""
import json

import pytest

from algo.comp import claude
from algo.comp import config as C


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "OUT", tmp_path)
    monkeypatch.setattr(C, "MARKET", tmp_path / "market")
    (tmp_path / "market").mkdir()
    (tmp_path / C.DISCRETIONARY["CLAUDE"][0]).mkdir(parents=True, exist_ok=True)
    return tmp_path / C.DISCRETIONARY["CLAUDE"][0] / "book.json"


def test_missing_book_is_a_fresh_start(out):
    assert claude.free_cash() == C.CAPITAL and claude.open_positions() == {}


def test_corrupt_book_raises_not_full_cash_and_flat(out):
    out.write_text('{"cash": 1234.5, "open": [{"id": "X1"')          # torn write
    with pytest.raises(ValueError):
        claude.free_cash()
    with pytest.raises(ValueError):
        claude.open_positions()


def test_valid_book_read(out):
    out.write_text(json.dumps(dict(cash=1234.5, open=[dict(id="X1", symbol="NFO:A")])))
    assert claude.free_cash() == 1234.5 and list(claude.open_positions()) == ["X1"]


def test_corrupt_chain_file_is_logged_and_skipped(out, capsys):
    (C.MARKET / "chain_NIFTY.csv").write_text("symbol,bid\nNFO:A,1\n")
    (C.MARKET / "chain_SENSEX.csv").write_bytes(b'"unterminated\n\x00')
    ch = claude.chain()
    assert "NFO:A" in ch
    assert "chain_SENSEX.csv" in capsys.readouterr().err


def test_snap_ref_logs_corrupt_now_json(out, capsys):
    (C.MARKET / "now.json").write_text("{bad")
    r = claude._snap_ref()
    assert r["now_snapshot_ist"] is None and "now.json" in capsys.readouterr().err
