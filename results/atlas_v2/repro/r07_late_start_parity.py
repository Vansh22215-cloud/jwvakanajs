"""R07 live.trend() takes every 5-min bar stamped <= now - 5 min; the backtest (trend_options.signal) takes bars
<= 13:25. A late start (Actions lag) changes the decision: here move +1.0% at 13:25 (no trade in the backtest) but
+1.3% by 13:40 -> live trades. No test asserts live == backtest on a fixed input."""
import numpy as np, pandas as pd
from algo.atlas.research import trend_options as T
idx = pd.date_range("2026-12-15 09:15", "2026-12-15 13:40", freq="5min")
c = np.r_[np.linspace(24000, 24240, len(idx) - 3), 24280, 24300, 24320]
b = pd.DataFrame(dict(open=np.r_[24000, c[:-1]], high=c + 2, low=c - 2, close=c), index=idx)
def live_side(now):                                    # algo/live.py:296-303, verbatim logic
    x = b[b.index <= now - pd.Timedelta(minutes=5)]
    o0, cl = float(x.open.iloc[0]), float(x.close.iloc[-1]); vw = float(((x.high + x.low + x.close) / 3).mean())
    mv = cl / o0 - 1
    return (1 if (mv >= 0.012 and cl > vw) else -1 if (mv <= -0.012 and cl < vw) else 0), round(mv * 100, 2)
print("backtest signal:", T.signal(b))
print("live at 13:30:", live_side(pd.Timestamp("2026-12-15 13:30")), "| live started 13:45:", live_side(pd.Timestamp("2026-12-15 13:45")))
