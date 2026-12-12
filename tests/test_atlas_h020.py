"""H020 buy vs sell structures: legs are the right contracts, the BUY leg matches H014's trade, report runs."""
import numpy as np

from algo.atlas.research import h020 as H
from algo.atlas.research import trend_options as T
from tests.test_atlas_h015 import market


def test_legs():
    assert H.legs("B1", -1, 24000) == [(24050, "PE", 1)]            # live: buy 1-ITM PE on a bearish signal
    assert H.legs("S1", -1, 24000) == [(23950, "CE", -1)]           # owner's idea: sell 1-ITM CE
    assert H.legs("SP", -1, 24000) == [(24000, "CE", -1), (24200, "CE", 1)]
    assert H.legs("S1", 1, 24000) == [(24050, "PE", -1)] and H.legs("B1", 1, 24000) == [(23950, "CE", 1)]


def test_buy_leg_matches_h014_and_report_runs():
    data, months = market(60)
    kw = dict(months=months, data={"NIFTY": data})
    t = H.run(**kw)
    ref = T.run(indices=("NIFTY",), **kw)
    ref = ref[ref["skip"].isna()].set_index("day")
    assert len(t) > 5
    m = t.set_index("day").join(ref[["net"]], how="inner")
    close = np.isclose(m.net_B1, m.net, atol=2.0)                   # gap fill may only make it worse
    assert close.mean() > 0.9 and (m.net_B1 <= m.net + 2.0).all()
    c = H.run(control=True, **kw)
    s = H.run(spread=0.01, cost_mult=1.5, **kw)
    md = H.report({"live": (H.add_vix(t), "x"), "ctrl": (H.add_vix(c), "c")},
                  {"live": s, "ctrl": H.run(control=True, spread=0.01, cost_mult=1.5, **kw)}, "NOT MET (test)")
    assert "SELL 1-ITM opposite" in md and "Owner's book" in md and "WHEN" in md
