"""Regime inputs for H021-H025 (all known at the day's close; never later): India VIX IV rank / percentile, a VRP
proxy (VIX - 20-day realised NIFTY vol) and the event days we hold (budgets, election results)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ...research import DATA

EVENTS = pd.to_datetime(["2019-02-01", "2019-07-05", "2020-02-01", "2021-02-01", "2022-02-01", "2023-02-01",
                         "2024-02-01", "2024-07-23", "2025-02-01", "2026-02-01", "2019-05-23", "2024-06-04"]).date


def daily_close(name: str) -> pd.Series:
    """Daily close series (index = date) from the 5-minute file (the last bar of each day)."""
    f = DATA / f"{name}_5minute.parquet"
    x = pd.read_parquet(f)["close"]
    return x.groupby(x.index.date).last()


def table(vix: pd.Series | None = None, nifty: pd.Series | None = None) -> pd.DataFrame:
    """Per day: vix, ivr, ivp, rv20, vrp, ret20 (NIFTY 20-day return %). Windows end AT that day (inclusive)."""
    vix = daily_close("INDIAVIX") if vix is None else vix
    nifty = daily_close("NIFTY") if nifty is None else nifty
    v = vix.astype(float)
    lo, hi = v.rolling(252, min_periods=120).min(), v.rolling(252, min_periods=120).max()
    ivr = 100 * (v - lo) / (hi - lo).replace(0, np.nan)
    ivp = v.rolling(252, min_periods=120).apply(lambda a: 100 * (a[:-1] < a[-1]).mean(), raw=True)
    n = nifty.astype(float)
    r = np.log(n).diff()
    rv = r.rolling(20).std() * np.sqrt(252) * 100
    out = pd.DataFrame(dict(vix=v, ivr=ivr, ivp=ivp)).join(
        pd.DataFrame(dict(rv20=rv, ret20=100 * (n / n.shift(20) - 1))), how="outer")
    out["vrp"] = out.vix - out.rv20
    return out


def event_between(a, b) -> bool:
    return any(a <= e <= b for e in EVENTS)


def tercile(s: pd.Series) -> pd.Series:
    """Thirds by rank (ties broken by order, so constant inputs still split)."""
    if s.notna().sum() < 9:
        return pd.Series(np.nan, index=s.index)
    return pd.qcut(s.rank(method="first"), 3, labels=["low", "mid", "high"])
