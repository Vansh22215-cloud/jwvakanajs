"""R02 live.close() closes only condors: an open trend trade (process killed mid-loop) stays open forever."""
import json, tempfile
from pathlib import Path
import algo.live as L
d = Path(tempfile.mkdtemp()); L.PAPER_F = d / "p.json"; L.LOG_F = d / "log.md"
today = str(L.now().date())
L.save_book([dict(day=today, strat="trend", index="NIFTY", sym="NFO:X", lot=65, entry=100.0, status="open")])
class K:
    def ltp(self, s): return {x: 50.0 for x in s}
L.tell = lambda *a, **k: None
L.close(K())
print("trend trade status after close():", L.load_book()[0]["status"])
