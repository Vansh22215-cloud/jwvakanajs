"""NSE weekday trading holidays (config/nse_holidays.json) - audit B07 / A5. No market-data or broker imports."""
import json
from datetime import date
from pathlib import Path

HOLIDAYS_F = Path(__file__).resolve().parent.parent / "config" / "nse_holidays.json"


def nse_holidays(year):
    """Weekday NSE trading holidays of `year`, or None if that year is not listed."""
    try:
        days = json.loads(HOLIDAYS_F.read_text()).get(str(year))
    except (OSError, ValueError):
        days = None
    return None if days is None else {date.fromisoformat(x) for x in days}
