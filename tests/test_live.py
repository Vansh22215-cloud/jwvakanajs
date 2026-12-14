from datetime import date

import pandas as pd

from algo import live


def test_nearest_expiry_and_symbol():
    inst = pd.DataFrame([dict(name="NIFTY", expiry=date(2026, 12, 1), strike=26000.0, instrument_type="CE",
                              tradingsymbol="NIFTY25D0126000CE"),
                         dict(name="NIFTY", expiry=date(2026, 12, 8), strike=26000.0, instrument_type="CE",
                              tradingsymbol="X")])
    assert live.nearest_expiry(inst, "NIFTY", date(2026, 11, 30)) == date(2026, 12, 1)
    assert live.symbol(inst, "NIFTY", date(2026, 12, 1), 26000.0, "CE") == "NFO:NIFTY25D0126000CE"
    assert live.symbol(inst, "NIFTY", date(2026, 12, 1), 26050.0, "CE") is None


def test_next_trading_day_skips_weekend():
    assert live.next_trading_day(date(2026, 11, 27)) == date(2026, 11, 30)


def test_demand_scan_accepts_live_frame():
    import numpy as np
    from algo.demand import bars, scan
    h = bars("NIFTY", "60minute").tail(400)
    out = scan("NIFTY", "60minute", df=h.copy(), up=np.ones(len(h), bool))
    assert isinstance(out, list)


def test_brake_turns_on_after_net_negative_last_ten(tmp_path, monkeypatch):
    import json
    from algo import live
    f = tmp_path / "book.json"
    monkeypatch.setattr(live, "PAPER_F", f)
    book = [dict(strat="trend", status="closed", closed=f"2026-11-{d:02d} 15:15", pnl=-500) for d in range(1, 11)]
    f.write_text(json.dumps(book))
    assert live.brake()[0] is True
    book.append(dict(strat="demand", status="closed", closed="2026-11-12 15:15", pnl=9000))
    f.write_text(json.dumps(book))
    assert live.brake()[0] is False
    f.write_text(json.dumps(book[:5]))
    assert live.brake()[0] is False                     # fewer than 10 trades: no brake yet


def test_sl_order_trigger_and_limit_on_tick():
    from algo.live import sl_order
    trig, lim = sl_order(48.287)
    assert trig == 48.3 and lim == 46.85 and lim < trig
    assert sl_order(0.5) == (0.5, 0.4)


def test_real_line_uses_real_balance(tmp_path, monkeypatch):
    import json
    from algo import live
    monkeypatch.setattr(live, "ROOT", tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "fund.json").write_text(json.dumps({"real_fund": 31155}))
    txt, fits, inv = live.real_line(52.65, 550)
    assert fits and inv == 52.65 * 550 and "31,155" in txt
    trig = float(txt.split("trigger ₹")[1].split(" ")[0])
    lim = float(txt.split("limit ₹")[1].split("\n")[0])
    from algo import options as O
    worst = (52.65 - lim) * 550 + O.charges(52.65 * 550, lim * 550, 2)
    assert worst <= 0.05 * 31155 and trig > lim               # even a fill at the limit stays within 5%
    txt, fits, _ = live.real_line(52.65, 550, already_used=10000)
    assert not fits and "Skip" in txt


def test_cap_price_includes_costs():
    from algo import options as O
    from algo.live import cap_price
    px = cap_price(42.5, 400, 2400)
    loss = (42.5 - px) * 400 + O.charges(42.5 * 400, px * 400, 2)
    assert abs(loss - 2400) < 1 and px > 42.5 - 2400 / 400


def test_fund_reset_to_owner_amount(tmp_path, monkeypatch):
    """Owner, 11 Dec 2026: ATLAS's paper fund restarts at Rs 25,271.35 on 14 Dec; older P&L keeps the old record."""
    import json
    from algo import live
    f = tmp_path / "book.json"
    monkeypatch.setattr(live, "PAPER_F", f)
    monkeypatch.setattr(live, "ROOT", tmp_path)                     # no stock_paper.json -> index P&L only
    f.write_text(json.dumps([dict(strat="trend", status="closed", closed="2026-11-30 15:15", pnl=9297),
                             dict(strat="trend", status="closed", closed="2026-12-15 15:15", pnl=500)]))
    assert live.CAPITAL == 25_271.35 and live.MAX_LOSS_TRADE == 0.05 * 25_271.35
    assert live.fund_now(before="2026-12-11") == 48_000 + 9297         # history unchanged
    assert live.fund_now(before="2026-12-14") == 25_271.35             # restart, old P&L not carried
    assert abs(live.fund_now() - 25_771.35) < 1e-6                     # P&L from the reset day counts
    assert live.lots_now() == 1


def test_close_sweeps_todays_orphan_open_trend_trade(tmp_path, monkeypatch):
    """Audit B01: if the 13:30-15:15 watch loop dies, 15:26 close() must still exit (and alert) the open trend trade."""
    monkeypatch.setattr(live, "PAPER_F", tmp_path / "p.json")
    monkeypatch.setattr(live, "LOG_F", tmp_path / "log.md")
    sent = []
    monkeypatch.setattr(live, "tell", lambda *a, **k: sent.append(k.get("text", a[0] if a else "")))
    today = str(live.now().date())
    live.save_book([dict(day=today, strat="trend", index="NIFTY", sym="NFO:X", lot=65, entry=100.0, status="open"),
                    dict(day="2026-01-02", strat="trend", index="NIFTY", sym="NFO:Y", lot=65, entry=1.0,
                         status="closed", pnl=5)])

    class K:
        def ltp(self, s):
            return {x: 50.0 for x in s}

    live.close(K())
    b = live.load_book()
    assert b[0]["status"] == "closed" and b[0]["exit"] == live.paper_fill(50.0, -1) and b[0]["pnl"] < 0
    assert b[1]["pnl"] == 5                                  # history untouched
    assert any("SELL X" in s for s in sent)                  # the owner gets an exit alert


def test_corrupt_book_raises_instead_of_wiping_history(tmp_path, monkeypatch):
    """Audit B02: a corrupt book must fail loudly (not read as [] and then be overwritten); a missing one is []."""
    import pytest
    f = tmp_path / "p.json"
    monkeypatch.setattr(live, "PAPER_F", f)
    assert live.load_book() == []                          # first run: no file yet
    f.write_text('[{"day": "2026-12-01", "pnl": -300}, {"da')  # half-written file
    with pytest.raises(ValueError):
        live.load_book()
    assert f.read_text().startswith('[{"day"')             # nothing overwritten


def test_save_book_is_atomic(tmp_path, monkeypatch):
    """Audit B02: a crash half-way through a save must leave the previous book intact."""
    import pathlib
    import pytest
    f = tmp_path / "p.json"
    monkeypatch.setattr(live, "PAPER_F", f)
    live.save_book([dict(a=1)])
    real = pathlib.Path.write_text

    def torn(self, data, *a, **k):
        real(self, data[:5], *a, **k)
        raise OSError("runner killed mid-write")

    monkeypatch.setattr(pathlib.Path, "write_text", torn)
    with pytest.raises(OSError):
        live.save_book([dict(a=2)])
    monkeypatch.setattr(pathlib.Path, "write_text", real)
    assert live.load_book() == [dict(a=1)]
    assert [p.name for p in tmp_path.iterdir()] == ["p.json"]


def test_trend_late_start_uses_only_bars_to_1325_like_the_backtest(tmp_path, monkeypatch):
    """Audit B06: an Actions start at 13:45 must decide on the same bars (<= 13:25) as trend_options.signal."""
    import numpy as np
    from datetime import datetime
    from algo.atlas.research import trend_options as T
    idx = pd.date_range("2026-12-15 09:15", "2026-12-15 13:40", freq="5min")
    c = np.r_[np.linspace(24000, 24240, len(idx) - 3), 24280, 24300, 24320]      # +1.0% at 13:25, +1.3% by 13:40
    bars = pd.DataFrame(dict(open=np.r_[24000, c[:-1]], high=c + 2, low=c - 2, close=c), index=idx)
    assert T.signal(bars) is None                                                 # the rule: no trade

    class K:
        def instruments(self):
            return pd.DataFrame([dict(name=n, expiry=date(2026, 12, 15), strike=1.0, instrument_type="CE",
                                      tradingsymbol="Z") for n in ("NIFTY", "BANKNIFTY")])

        def candles(self, *a, **k):
            return bars

        def ltp(self, s):
            raise AssertionError("no trade expected")

    monkeypatch.setattr(live, "PAPER_F", tmp_path / "p.json")
    monkeypatch.setattr(live, "now", lambda: datetime(2026, 12, 15, 13, 45))
    monkeypatch.setattr(live, "may_open", lambda: True)
    said = []
    monkeypatch.setattr(live, "tell", lambda *a, **k: said.append(k.get("text", "")))
    live.trend(K())
    assert live.load_book() == []
    assert len(said) == 2 and all("+1.00%" in s and "no afternoon trend" in s for s in said)
