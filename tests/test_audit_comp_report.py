"""Audit P4 scaffold: algo/comp/report.py (metrics, daily ledgers, markdown + dashboard). Synthetic books only."""
import math

import pandas as pd
import pytest

from algo.comp import config as C
from algo.comp import report as R
from algo.comp.engine import Book


def _trade(i, net, day="2026-12-14", sym="NFO:NIFTY25DEC26000CE", typ="CE"):
    return dict(id=f"T{i}", symbol=sym, qty=65, entry_px=100.0, exit_px=100 + net / 65, opened=f"{day} 10:0{i}:00",
                closed=f"{day} 11:0{i}:00", exit_reason="target", net=net, gross=net + 40, charges=40.0,
                planned_loss=700.0, held_min=60, index="NIFTY", type=typ, dte_at_entry=1)


def _book(name, nets, eqs):
    b = Book(name)
    b.trades = [_trade(i, n) for i, n in enumerate(nets)]
    b.fills = [dict(charges=20.0) for _ in range(2 * len(nets))]
    b.equity = [dict(t=f"2026-12-{14 + k // 3} 1{k % 3}:00:00", equity=e, unrealised=0.0, open_cost=0.0 if k % 2 else 5000.0)
                for k, e in enumerate(eqs)]
    return b


META = dict(status="active", rules_version="1.6", start="2026-12-14", days=["2026-12-14"], tape_snapshots=10,
            claude_log_intact=True)


def test_happy_metrics_streaks_and_reports(tmp_path):
    b = _book("CLAUDE", [500.0, 300.0, -200.0], [C.CAPITAL, C.CAPITAL + 500, C.CAPITAL + 800, C.CAPITAL + 600])
    m = R.metrics(b)
    assert m["trades"] == 3 and m["wins"] == 2 and m["win_rate"] == 66.7
    assert m["realised"] == 600.0 and m["profit_factor"] == 4.0
    assert m["max_consecutive_wins"] == 2 and m["max_consecutive_losses"] == 1
    assert m["max_drawdown_rs"] == -200.0 and m["charges_incl_open"] == 120.0
    assert m["by_CE_PE"] == {"CE": dict(trades=3, net=600.0)}
    books = {n: _book(n, [100.0], [C.CAPITAL, C.CAPITAL + 100]) for n in C.TRADERS}
    books["CLAUDE"] = b
    R.write_reports(books, META, tmp_path)
    for f in ("daily.csv", "state.json", "summary.md", "dashboard.html", "claude/book.json", "claude/book.md"):
        assert (tmp_path / f).exists(), f
    d = pd.read_csv(tmp_path / "daily.csv")
    assert set(d.trader) == set(C.TRADERS)
    assert "ATLAS" in (tmp_path / "summary.md").read_text()


def test_edge_empty_book_and_empty_chart():
    b = Book("CLAUDE")
    m = R.metrics(b)
    assert m["trades"] == 0 and m["win_rate"] is None and m["capital_now"] == round(C.CAPITAL, 2)
    assert R.daily(b).empty and "equity_close" in R.daily(b).columns
    assert R._streak([]) == 0
    assert "No data yet" in R.line_svg({"CLAUDE": []})
    assert "<svg" in R.line_svg({"CLAUDE": [("a", 5.0)]})          # single point, hi == lo: no div-by-zero
    assert "No closed trades" in R.dashboard({n: Book(n) for n in C.TRADERS},
                                             {n: R.metrics(Book(n)) for n in C.TRADERS}, META, R.daily(Book("CLAUDE")))


def test_failure_malformed_rows_and_hostile_text():
    assert R.fmt(None) == "–" and R.fmt(float("nan")) == "–" and R.fmt(-1234.4) == "−₹1,234"
    assert R.fmt("<script>") == "&lt;script&gt;"
    b = _book("CLAUDE", [-100.0, -50.0], [C.CAPITAL, C.CAPITAL - 150])
    m = R.metrics(b)                                             # all losers: PF = 0, no avg_win, no crash
    assert m["profit_factor"] == 0.0 and m["avg_win"] is None
    bad = _book("CLAUDE", [], [C.CAPITAL])
    del bad.equity[0]["unrealised"]                              # malformed equity row fails loudly, not silently 0
    with pytest.raises(AttributeError):
        R.metrics(bad)
    books = {n: _book(n, [10.0], [C.CAPITAL]) for n in C.TRADERS}
    books["CLAUDE"].trades[0]["exit_reason"] = "<img src=x onerror=alert(1)>"
    ms = {n: R.metrics(bk) for n, bk in books.items()}
    html_ = R.dashboard(books, ms, META, pd.concat([R.daily(bk) for bk in books.values()]))
    assert "<img src=x" not in html_ and "&lt;img" in html_
    assert not math.isnan(ms["CLAUDE"]["realised"])
