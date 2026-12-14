"""A4: every hard-coded charge implementation must equal the config-driven one (config/atlas/charges.yaml), so the
live alerts, the competition engine and the research cannot drift apart silently."""
import pytest

from algo import trendfut
from algo.atlas import costs
from algo.comp import config as CC

CASES = [(20_000, 25_000), (3_000, 500), (14_430, 13_465), (140_440, 134_620)]


@pytest.mark.parametrize("seg,exch", [("NFO", "NSE"), ("BFO", "BSE")])
def test_competition_engine_fill_charges_match_config(seg, exch):
    for b, s in CASES:
        comp = CC.fill_charges(seg, "buy", b) + CC.fill_charges(seg, "sell", s)
        assert comp == pytest.approx(costs.charges("options", b, s, 2, exch), abs=1e-6), (exch, b, s)


def test_trendfut_futures_charges_match_config():
    for e, x, lot in [(22_000.0, 22_150.0, 65), (25_900.0, 25_800.0, 75)]:
        for side in (1, -1):
            buy, sell = (e, x) if side > 0 else (x, e)
            assert trendfut.charges(e, x, side, lot) == pytest.approx(
                costs.charges("futures", buy * lot, sell * lot, 2), abs=1e-6)
