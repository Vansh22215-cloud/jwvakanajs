"""R08 live.MAX_LOSS_TRADE is 5% of the CONSTANT CAPITAL (Rs 25,271), not of the current fund: after losses the
paper cap no longer equals 5% of what is left (GOAL.md: 5% of the fund)."""
import algo.live as L
for fund in (25_271.35, 15_000.0, 10_000.0):
    print(f"fund Rs {fund:,.0f}: cap Rs {L.MAX_LOSS_TRADE:,.0f} = {100 * L.MAX_LOSS_TRADE / fund:.1f}% of the fund")
