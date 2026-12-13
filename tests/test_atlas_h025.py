"""H025 debit spreads: legs, B1 identical to H020's naked buy, ORB signal set and report run."""
import numpy as np

from algo.atlas.research import h020 as H20
from algo.atlas.research import h025 as H
from tests.test_atlas_h015 import market


def test_debit_legs():
    assert H20.legs("D1", 1, 24000) == [(23950, "CE", 1), (24050, "CE", -1)]
    assert H20.legs("D2", -1, 24000) == [(24000, "PE", 1), (23800, "PE", -1)]


def test_sets_and_report():
    data, months = market(60)
    kw = dict(months=months, data={"NIFTY": data})
    t = H20.run(structs=H.STRUCTS, **kw)
    ref = H20.run(**kw)
    assert len(t) > 5 and np.allclose(t.set_index("day").net_B1, ref.set_index("day").net_B1.reindex(t.day))
    o = H.orb_set(data=data, months=months)
    assert {"net_D1", "net_D2"} <= set(t.columns)
    md = H.report({"all": (t, "x"), "orb": (o, "o")}, {"all": t}, "test")
    assert "debit spread" in md and "mean/std" in md
