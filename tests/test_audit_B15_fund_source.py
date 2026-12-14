"""Audit B15: fund values that must agree come from one place; the stale Rs 31,155 fallback is gone."""
import json
from pathlib import Path

import algo.comp.config as CC
import algo.live as L
import algo.trendfut as TF

ROOT = Path(__file__).resolve().parent.parent


def test_trendfut_uses_the_real_fund_file():
    assert TF.FUND == L.real_fund() == json.loads((ROOT / "config" / "fund.json").read_text())["real_fund"]
    assert TF.MAX_RISK == 0.05 * TF.FUND


def test_paper_and_competition_capital_agree_while_owner_keeps_them_equal():
    # owner, 11 Dec 2026: ATLAS's paper fund and both competition funds restart at Rs 25,271.35 on 14 Dec.
    # If the owner changes one of them, update this test on purpose.
    assert L.CAPITAL == CC.CAPITAL == 25_271.35
