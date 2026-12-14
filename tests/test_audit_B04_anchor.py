"""Audit B04/B11: the semi-synthetic pricer only uses prices known at entry.
Expiry day: IV from that day's REAL open print (+ index open); other days: the previous trading day's close."""
import numpy as np
import pandas as pd
import pytest

from algo.atlas.options import pricing as P
from algo.atlas.research import trend_options as T

from tests.test_atlas_h014 import day_bars, eod


def eod_open(m1, day, exp, vol):
    """Bhavcopy rows whose OPEN is priced at the index open with `vol` (close keeps a different vol)."""
    e = eod(m1, day, exp, vol=0.30)
    S, t = float(m1["open"].iloc[0]), m1.index[0]
    tt = P.t_years(t, pd.Timestamp(f"{exp} 15:30"))
    e["open"] = [float(P.price(S, k, tt, vol, 0.065, 1 if ty == "CE" else -1)) for k, ty in zip(e.strike, e.type)]
    return e


def setup(exp):
    p1, _ = day_bars("2026-01-07", drift=0.0, seed=4, S0=23950.0)
    m1, _ = day_bars("2026-01-08")
    e = {"2026-01-07": eod(p1, "2026-01-07", exp, vol=0.12), "2026-01-08": eod_open(m1, "2026-01-08", exp, vol=0.20)}
    g1 = {pd.Timestamp("2026-01-07").date(): p1, pd.Timestamp("2026-01-08").date(): m1}
    days = sorted(g1)
    return (lambda d: e.get(d, pd.DataFrame())), g1, days, m1


def iv_of(pr, exp, k=24500.0):
    return pr.iv(exp, k, "CE")


def test_expiry_day_uses_open_print():
    exp = "2026-01-08"
    eod_of, g1, days, m1 = setup(exp)
    pr, lab = T.anchor_pricer(eod_of, g1, days, 1, "NIFTY", 0.065, 0, anchor="entry")
    assert lab == "open_print" and abs(iv_of(pr, exp) - 0.20) < 0.01
    old, lab0 = T.anchor_pricer(eod_of, g1, days, 1, "NIFTY", 0.065, 0, anchor="legacy")
    assert lab0 == "prev_day" and abs(iv_of(old, exp) - 0.12) < 0.01            # the B04 bias: yesterday's IV


def test_non_expiry_day_uses_previous_close():
    exp = "2026-01-15"
    eod_of, g1, days, m1 = setup(exp)
    pr, lab = T.anchor_pricer(eod_of, g1, days, 1, "NIFTY", 0.065, 7, anchor="entry")
    assert lab == "prev_close" and abs(iv_of(pr, exp) - 0.12) < 0.01
    old, lab0 = T.anchor_pricer(eod_of, g1, days, 1, "NIFTY", 0.065, 7, anchor="legacy")
    assert lab0 == "same_day" and abs(iv_of(old, exp) - 0.30) < 0.01            # B11: today's 15:30 close IV


def test_no_lookahead_same_day_close_cannot_move_price():
    exp = "2026-01-15"
    eod_of, g1, days, m1 = setup(exp)
    a, _ = T.anchor_pricer(eod_of, g1, days, 1, "NIFTY", 0.065, 7, anchor="entry")
    e2 = eod_of("2026-01-08").assign(close=lambda x: x.close * 3)
    b, _ = T.anchor_pricer(lambda d: e2 if d == "2026-01-08" else eod_of(d), g1, days, 1, "NIFTY", 0.065, 7,
                           anchor="entry")
    t = pd.Timestamp("2026-01-08 13:30")
    assert a.price(exp, 24000.0, "CE", 24000.0, t) == b.price(exp, 24000.0, "CE", 24000.0, t)


def test_missing_open_print_is_skipped_not_guessed():
    exp = "2026-01-08"
    eod_of, g1, days, m1 = setup(exp)
    e = eod_of("2026-01-08").drop(columns="open")
    pr, lab = T.anchor_pricer(lambda d: e if d == "2026-01-08" else eod_of(d), g1, days, 1, "NIFTY", 0.065, 0,
                              anchor="entry")
    assert pr is None and lab == "no expiry-day open print"


def test_bad_anchor_rejected():
    eod_of, g1, days, _ = setup("2026-01-15")
    with pytest.raises(ValueError):
        T.anchor_pricer(eod_of, g1, days, 1, "NIFTY", 0.065, 7, anchor="close")


def test_h014_run_labels_entry_anchor():
    day = "2026-01-08"
    p1, p5 = day_bars("2026-01-07", drift=0.0, seed=4, S0=23950.0)
    m1, m5 = day_bars(day, drift=0.00006)                      # ~1.5% by 13:25: the 1-ITM strike is near the open
    e = pd.concat([eod(p1, "2026-01-07", day), eod_open(m1, day, day, vol=0.40)])
    t = T.run(months=lambda ym: e, indices=("NIFTY",), data={"NIFTY": (pd.concat([p1, m1]), pd.concat([p5, m5]))})
    ok = t[t["skip"].isna()] if "skip" in t else t
    assert len(ok) == 1 and ok.iloc[0].anchor == "open_print" and np.isfinite(ok.iloc[0].net)
