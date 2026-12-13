"""H023: previous-day regime join is causal; tercile verdict logic."""
import numpy as np
import pandas as pd

from algo.atlas.research import h023 as H


def test_prev_regime_uses_the_day_before():
    reg = pd.DataFrame(dict(ivr=[10.0, 20.0, 30.0], vrp=[1.0, 2.0, 3.0]),
                       index=pd.to_datetime(["2026-01-05", "2026-01-06", "2026-01-07"]).date)
    out = H._prev_regime(pd.Series(["2026-01-06", "2026-01-07", "2026-01-05"]), reg)
    assert out.ivr.tolist()[:2] == [10.0, 20.0] and np.isnan(out.ivr.iloc[2])


def test_analyse_directions():
    rng = np.random.default_rng(0)
    ivr = rng.uniform(0, 100, 600)
    g = pd.DataFrame(dict(ivr=ivr, vrp=rng.normal(size=600), year=np.r_[np.full(300, 2020), np.full(300, 2024)],
                          net=10 * ivr + rng.normal(0, 50, 600)))
    assert H.analyse(g, "ivr", 1)["verdict"] == "USEFUL selector"
    assert H.analyse(g, "ivr", -1)["verdict"] == "OPPOSITE of prediction"
    assert H.analyse(g, "vrp", 1)["verdict"] == "no effect"
    assert "INCONCLUSIVE" in H.analyse(g.head(10), "ivr", 1)["verdict"]
    assert "USEFUL" in H.report({"x": (g, 1)})
