"""Competition constants - the same for both traders. Changing any of these is a versioned rule change (RULES_VERSION)
that must be reported in results/comp/CHANGES.md."""
from pathlib import Path

RULES_VERSION = "1.7 (15 Dec 2026)"
ROOT = Path(__file__).resolve().parents[2]
TAPE = ROOT / "data" / "comp" / "tape"            # encrypted in git (data/** filter)
OUT = ROOT / "results" / "comp"                   # readable: ledgers, state, dashboard, market summaries
MARKET = OUT / "market"
CLAUDE_LOG = OUT / "claude" / "decisions.jsonl"   # append-only, hash-chained
CLAUDE_JOURNAL = OUT / "claude" / "journal.md"
GEMINI_LOG = OUT / "gemini" / "decisions.jsonl"   # Trader C (rules 1.2): same format, written by algo.comp.gemini

CAPITAL = 25_271.35   # 1.6 (owner, 11 Dec): both traders restart on the working balance from 14 Dec
ALL_TRADERS = ("ATLAS", "CLAUDE", "GEMINI")
# 1.3 (owner, 8 Dec evening): the competition starts with ATLAS and Claude only; Gemini (Trader C) is switched off
# until the owner adds it (its free API key allows only 20 calls a day). Turning it on later is a versioned change.
GEMINI_ENABLED = False
TRADERS = ALL_TRADERS if GEMINI_ENABLED else ("ATLAS", "CLAUDE")
DISCRETIONARY = {"CLAUDE": ("claude", "C"), "GEMINI": ("gemini", "G")}   # trader -> (folder, id prefix)
UNDERLYINGS = {"NIFTY": dict(exch="NFO", spot="NSE:NIFTY 50", step=50, token=256265),
               "SENSEX": dict(exch="BFO", spot="BSE:SENSEX", step=100, token=None)}   # SENSEX token read live
VIX = "NSE:INDIA VIX"
WIDTH = 10                    # ATM +-10 listed strikes, 2 nearest expiries, CE and PE, per underlying
TICK = 0.05
SLIP_TICKS = 1                # one tick worse than the displayed book, on every fill (both traders)
FILL_TRIES = 3                # an order the displayed depth cannot fill is retried on the next snapshots, then unfilled
STALE_S = 90                  # a snapshot older than this after the decision cannot fill it (data gap -> retried / unfilled)
MAX_LOSS_TRADE = 1_700.0   # 1.7 (owner, 15 Dec: "raise it to 1700 for both"): planned loss at the stop incl. costs, both traders (was 5% = ₹1,264)
MAX_LOSS_DAY = 0.10 * CAPITAL     # no new entries once the day's realised loss reaches this (both)
FLAT_BY = "15:20"             # intraday positions are closed at the first snapshot at/after this time
OVERNIGHT = {"ATLAS": set(), "CLAUDE": set(), "GEMINI": set()}   # 1.1 (owner, 7 Dec): every trader intraday only - every position closed by FLAT_BY
FEED_EVERY_MIN = 3            # readable market summary + tape chunk + engine state are committed this often

# charges per executed order (Zerodha options, zerodha.com/charges as recorded in algo/options.py, 4 Dec 2026)
BROKERAGE = 20.0
STT_SELL = 0.0015
EXCH = {"NFO": 0.0003553, "BFO": 0.000325}
SEBI = 0.000001
STAMP_BUY = 0.00003
GST = 0.18


def fill_charges(exch, side, value):
    """Charges of one executed order of `value` rupees premium. side 'buy' or 'sell'."""
    ex, sebi = EXCH[exch] * value, SEBI * value
    c = BROKERAGE + ex + sebi + GST * (BROKERAGE + ex + sebi)
    return c + (STT_SELL * value if side == "sell" else STAMP_BUY * value)
