"""H028b - STRAT_06 / STRAT_07 with the owner's gap_model / bias_model, plus the pricing-artifact validation run.
Pre-registration: results/atlas_v2/H028b_prereg.md (with its addendum).
  python -m algo.atlas.research.h028b -> results/atlas_v2/H028b.md, H028b_trades.csv.gz"""
from .h028 import main

if __name__ == "__main__":
    main(only={"STRAT_06", "STRAT_07"}, name="H028b")
