"""R05 live.next_trading_day() skips weekends only. Expiry Tue 17 Mar 2026 after a Monday holiday (hypothetical
16 Mar): on Fri 13 Mar the live rule (expiry today or next trading day) says NO; the backtest (actual next trading
day from the data) says YES -> live/backtest disagree on holiday-adjacent days."""
from datetime import date
import algo.live as L
fri, tue = date(2026, 3, 13), date(2026, 3, 17)
print("live next_trading_day(Fri) =", L.next_trading_day(fri), "-> live day?", tue in (fri, L.next_trading_day(fri)),
      "| backtest (next day in data = Tue) -> live day? True")
