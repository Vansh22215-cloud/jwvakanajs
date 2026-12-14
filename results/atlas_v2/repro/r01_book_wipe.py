"""R01 live.load_book() swallows a corrupt paper_trades.json -> [] ; the next save_book() keeps only the new trade."""
import json, tempfile
from pathlib import Path
import algo.live as L
d = Path(tempfile.mkdtemp())
L.PAPER_F = d / "paper_trades.json"
hist = [dict(day="2026-12-10", strat="trend", index="NIFTY", status="closed", pnl=-2000.0, closed="2026-12-14 13:40:00")] * 3
L.PAPER_F.write_text(json.dumps(hist)[:-5])               # truncated write (crash / partial write)
book = L.load_book()
print("load_book() on a corrupt file ->", book, "| day_pnl:", L.day_pnl("2026-12-14"))
book.append(dict(day="2026-12-14", strat="trend", index="NIFTY", status="open"))
L.save_book(book)
print("after save_book: trades in file =", len(json.loads(L.PAPER_F.read_text())), "(history had 3)")
