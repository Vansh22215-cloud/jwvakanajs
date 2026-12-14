"""End-of-day history of EVERY index and stock option and future, from the exchanges' own daily bhavcopy files:
NSE (NIFTY, BANKNIFTY, FINNIFTY, MIDCPNIFTY, all stock options) from 2019, BSE (SENSEX, BANKEX) from Jan 2024
(BSE's UDiFF archive starts there; earlier BSE files are not served in this format). Actual traded prices only.

Quirks handled (each has a test):
- NSE switched to UDiFF on 2024-07-08; the old format has no underlying price / lot size. Volume units differ by
  exchange (verified 10 Dec 2026 from traded value = units x (strike + premium)): NSE TtlTradgVol / CONTRACTS count
  CONTRACTS, BSE TtlTradgVol counts SHARES. qty (shares) and contracts are both filled where the lot is known; the old
  NSE format has no lot, so qty stays NaN there. check_units() raises if the value no longer matches the units.
- BSE reports ClsPric and SttlmPric = the index level for options on their expiry day; there `close` is set from
  LastPric, `settle` to NaN, and the row is flagged close_fixed=1.
- Only rows with volume or open interest are kept (untraded, zero-OI strikes carry no price information).

Storage: one parquet per month, encrypted, in GitHub Release assets (tools/relstore.py; ~15 MB/month).
  python -m algo.atlas.data.eod month YYYY-MM [out.parquet]      build a month (skips days already in out.parquet)"""
from __future__ import annotations

import io
import sys
import time
import zipfile
from datetime import date
from pathlib import Path

import pandas as pd
import requests

UA = {"User-Agent": "Mozilla/5.0"}
# 11 Dec 2026: nsearchives answered old files with a "Service Temporarily Unavailable" page under HTTP 200 after ~36 s,
# which the first backfill read as "holiday" - days went missing silently. archives.nseindia.com serves the same files
# in ~1 s. Neither server signals holidays reliably (BSE: 200 + HTML; NSE: 404 or a timeout), so the TRADING CALENDAR
# (NIFTY daily bars) decides which days must have a file; a trading day without one is an error, never a gap.
NSE_HOSTS = ("archives.nseindia.com", "nsearchives.nseindia.com")
CALENDAR = Path(__file__).resolve().parents[3] / "data" / "NIFTY_day.parquet"


# Trading days for which the exchange itself publishes no F&O bhavcopy (checked: 404 on both NSE hosts, 11 Dec 2026).
KNOWN_ABSENT = {"2021-03-30"}


class MissingFile(RuntimeError):
    pass


class CalendarError(RuntimeError):
    pass


MAX_GAP_DAYS = 30          # audit A5: NSE has never been shut this long; a longer hole = missing history


def trading_days(cal: Path = CALENDAR, max_age_days: int | None = None, today: date | None = None) -> set | None:
    """Trading days known from the NIFTY daily history (None when it is not available, e.g. still encrypted).
    Audit A5: raises CalendarError if the history has a hole > MAX_GAP_DAYS calendar days, or (max_age_days set) if its
    last day is older than that - otherwise missing days would silently be read as holidays."""
    try:
        x = pd.read_parquet(cal)
    except Exception:
        return None
    idx = x.index if isinstance(x.index, pd.DatetimeIndex) else pd.to_datetime(x["date"])
    days = sorted(set(pd.DatetimeIndex(idx).date))
    if not days:
        raise CalendarError(f"{cal.name}: empty trading calendar")
    gaps = [(a, b) for a, b in zip(days, days[1:]) if (b - a).days > MAX_GAP_DAYS]
    if gaps:
        raise CalendarError(f"{cal.name}: gap(s) > {MAX_GAP_DAYS} days: " + ", ".join(f"{a}..{b}" for a, b in gaps[:3]))
    if max_age_days is not None:
        age = ((today or date.today()) - days[-1]).days
        if age > max_age_days:
            raise CalendarError(f"{cal.name}: last trading day {days[-1]} is {age} days old (> {max_age_days})")
    return set(days)
UDIFF = date(2024, 7, 8)
BSE_FROM = date(2024, 1, 1)
KINDS = {"IDO": "OPTIDX", "STO": "OPTSTK", "IDF": "FUTIDX", "STF": "FUTSTK"}
COLS = ["day", "exch", "instrument", "symbol", "expiry", "strike", "type", "open", "high", "low", "close", "last",
        "settle", "underlying", "oi", "chg_oi", "qty", "contracts", "value", "trades", "lot", "close_fixed"]


def url(d: date, exch: str) -> str:
    if exch == "BSE":
        return f"https://www.bseindia.com/download/BhavCopy/Derivative/BhavCopy_BSE_FO_0_0_0_{d:%Y%m%d}_F_0000.CSV"
    if d >= UDIFF:
        return f"https://{NSE_HOSTS[0]}/content/fo/BhavCopy_NSE_FO_0_0_0_{d:%Y%m%d}_F_0000.csv.zip"
    mon = d.strftime("%b").upper()
    return f"https://{NSE_HOSTS[0]}/content/historical/DERIVATIVES/{d.year}/{mon}/fo{d:%d}{mon}{d.year}bhav.csv.zip"


def _csv(raw: bytes) -> pd.DataFrame | None:
    if raw[:2] == b"PK":
        z = zipfile.ZipFile(io.BytesIO(raw))
        raw = z.read(z.namelist()[0])
    if raw.lstrip()[:1] == b"<":                       # an HTML page = no file for that day (holiday / not served)
        return None
    return pd.read_csv(io.BytesIO(raw))


def parse(raw: bytes, d: date, exch: str) -> pd.DataFrame:
    df = _csv(raw)
    if df is None or df.empty:
        return pd.DataFrame(columns=COLS)
    if "TckrSymb" in df.columns:                         # UDiFF (NSE from 2024-07-08, BSE)
        df = df[df["FinInstrmTp"].isin(KINDS)]
        out = pd.DataFrame({
            "instrument": df["FinInstrmTp"].map(KINDS), "symbol": df["TckrSymb"],
            "expiry": pd.to_datetime(df["XpryDt"]).dt.date.astype(str), "strike": df["StrkPric"].fillna(0.0),
            "type": df["OptnTp"].fillna("FUT"), "open": df["OpnPric"], "high": df["HghPric"], "low": df["LwPric"],
            "close": df["ClsPric"], "last": df["LastPric"], "settle": df["SttlmPric"], "underlying": df["UndrlygPric"],
            "oi": df["OpnIntrst"], "chg_oi": df["ChngInOpnIntrst"], "value": df["TtlTrfVal"],
            "trades": df["TtlNbOfTxsExctd"], "lot": df["NewBrdLotQty"]})
        vol = df["TtlTradgVol"].astype(float)
        if exch == "BSE":
            out["qty"], out["contracts"] = vol, vol / out["lot"]
        else:
            out["qty"], out["contracts"] = vol * out["lot"], vol
    else:                                                # NSE old format (to 2024-07-05)
        df = df.rename(columns=str.strip)
        df = df[df["INSTRUMENT"].isin(KINDS.values())]
        out = pd.DataFrame({
            "instrument": df["INSTRUMENT"], "symbol": df["SYMBOL"].str.strip(),
            "expiry": pd.to_datetime(df["EXPIRY_DT"], format="%d-%b-%Y").dt.date.astype(str),
            "strike": df["STRIKE_PR"].astype(float), "type": df["OPTION_TYP"].replace("XX", "FUT"),
            "open": df["OPEN"], "high": df["HIGH"], "low": df["LOW"], "close": df["CLOSE"], "last": float("nan"),
            "settle": df["SETTLE_PR"], "underlying": float("nan"), "oi": df["OPEN_INT"], "chg_oi": df["CHG_IN_OI"],
            "qty": float("nan"), "contracts": df["CONTRACTS"], "value": df["VAL_INLAKH"] * 1e5, "trades": float("nan"),
            "lot": float("nan")})
    out.insert(0, "exch", exch)
    out.insert(0, "day", str(d))
    out["close_fixed"] = 0
    opt = out["type"].isin(["CE", "PE"])
    bad = opt & (out["expiry"] == str(d)) & out["underlying"].notna() & (out["close"] == out["underlying"])
    out.loc[bad, "close"] = out.loc[bad, "last"]
    out.loc[bad, "settle"] = float("nan")
    out.loc[bad, "close_fixed"] = 1
    check_units(out, exch)
    traded = out["qty"].fillna(out["contracts"]).fillna(0) > 0
    out = out[traded | (out["oi"].fillna(0) > 0)]
    return out[COLS].reset_index(drop=True)


def check_units(out: pd.DataFrame, exch: str):
    """Traded value per unit must be ~ strike + premium for options (exchanges quote notional turnover). With the
    wrong unit the ratio is off by the lot size (20-1800x), so a 0.8-1.25 band is a hard, unambiguous check."""
    o = out[out["type"].isin(["CE", "PE"]) & (out["contracts"].fillna(0) > 0) & (out["value"] > 0)]
    if len(o) < 20:
        return
    units = o["qty"] if o["qty"].notna().all() else None
    if units is None:                                              # old NSE: lot unknown -> per-contract value
        return
    r = (o["value"] / units / (o["strike"] + o["close"].clip(lower=0))).median()
    if not 0.8 <= r <= 1.25:
        raise ValueError(f"{exch} volume units look wrong: value/(qty x (strike+premium)) median {r:.2f}")


def compact(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in ("strike", "open", "high", "low", "close", "last", "settle", "underlying"):
        df[c] = df[c].astype("float32")
    return df


def _get(u: str, tries=4, sleep=0.6):
    """(status, body) - a 200 HTML page or a network error is retried (the server is busy), 404 is final."""
    last = None
    for k in range(tries):
        try:
            r = requests.get(u, headers=UA, timeout=45)
            time.sleep(sleep)
            if r.status_code == 404:
                return 404, b""
            r.raise_for_status()
            if r.content.lstrip()[:1] != b"<":
                return 200, r.content
            last = "HTML page instead of a file"
        except requests.RequestException as e:
            last = type(e).__name__
        time.sleep(2 * (k + 1))
    return None, last


def fetch_day(d: date, sleep=0.6, must=False) -> pd.DataFrame:
    """must=True (a known trading day): an NSE day without a file raises MissingFile. BSE gaps are only logged."""
    frames = []
    for exch in ("NSE", "BSE") if d >= BSE_FROM else ("NSE",):
        urls = [url(d, exch)] if exch == "BSE" else [url(d, exch).replace(NSE_HOSTS[0], h) for h in NSE_HOSTS]
        got = None
        for u in urls:
            st, body = _get(u, tries=4 if must or exch == "NSE" else 2, sleep=sleep)
            if st == 200:
                got = body
                break
        if got is None:
            if must and exch == "NSE":
                raise MissingFile(f"{d} NSE: no file from any host ({body})")
            if must:
                print(f"warning: {d} {exch}: no file")
            continue
        df = parse(got, d, exch)
        if must and exch == "NSE" and df.empty:
            raise MissingFile(f"{d} NSE: file parsed to 0 option/future rows")
        frames.append(df)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=COLS)


def _listed_trading_day(dd: date, today: date | None):
    """After the calendar ends (audit A5): True = a listed trading day that must have a file; None = a listed holiday;
    False = unknown (year not in config/nse_holidays.json, or today itself)."""
    from ...nsecal import nse_holidays
    hol = nse_holidays(dd.year)
    if hol is None or dd >= (today or date.today()):
        return False
    return None if dd in hol else True


def build_month(ym: str, out: Path, today: date | None = None, cal: set | None = None) -> dict:
    """Fill out.parquet with every trading day of month ym not already in it. With a calendar, only its trading days
    are fetched and each must yield an NSE file (else MissingFile and nothing is written); without one (days after the
    calendar ends), weekdays are tried: audit A5 - if config/nse_holidays.json lists that year, every non-holiday weekday
    before `today` must yield a file too (an empty answer is no longer read as a holiday); otherwise an empty answer is
    taken as a holiday, as before. `today` itself is never required (the file may not be published yet)."""
    y, m = map(int, ym.split("-"))
    old = pd.read_parquet(out) if out.exists() else pd.DataFrame(columns=COLS)
    have = set(old["day"].astype(str))
    end = min(pd.Timestamp(y, m, 1) + pd.offsets.MonthEnd(0), pd.Timestamp(today or date.today()))
    cal_end = max(cal) if cal else None
    new, empty = [], []
    first = pd.Timestamp(y, m, 1)
    weekdays = set(pd.bdate_range(first, end).date)
    extra = {x for x in (cal or ()) if first.date() <= x <= end.date()}   # weekend special sessions (Muhurat, Budget)
    for dd in sorted(weekdays | extra):
        if str(dd) in KNOWN_ABSENT:
            continue
        if str(dd) in have:
            continue
        known = cal is not None and dd <= cal_end
        if known and dd not in cal:
            continue                                         # holiday per the calendar
        listed = not known and _listed_trading_day(dd, today)
        if listed is None:
            continue                                         # holiday per config/nse_holidays.json
        try:
            df = fetch_day(dd, must=known or listed)
        except MissingFile as e:                             # keep the rest of the month; reported below
            print(f"error: {e}")
            continue
        (new if len(df) else empty).append(df if len(df) else str(dd))
    allf = pd.concat([old, *new], ignore_index=True) if new else old
    if len(allf):
        compact(allf).to_parquet(out, index=False, compression="zstd")
    days = set(allf["day"].astype(str)) if len(allf) else set()
    expect = {x for x in (cal or ()) if x.year == y and x.month == m and x <= end.date()}
    expect |= {x for x in weekdays if (cal_end is None or x > cal_end) and _listed_trading_day(x, today)}
    missing = sorted(str(x) for x in expect if str(x) not in days and str(x) not in KNOWN_ABSENT)
    return dict(month=ym, days=len(days), added_days=len(new), no_file_days=empty, missing_trading_days=missing,
                rows=len(allf))


def main(argv=None):
    a = argv or sys.argv[1:]
    if a[0] == "month":
        out = Path(a[2]) if len(a) > 2 else Path(f"eod_{a[1]}.parquet")
        cal = trading_days()
        print(f"calendar: {'NIFTY daily, to ' + str(max(cal)) if cal else 'NONE (weekdays; empty = holiday)'}")
        r = build_month(a[1], out, cal=cal)
        print(r)
        if r["missing_trading_days"]:
            raise SystemExit(f"{a[1]}: trading days without data: {r['missing_trading_days']}")


if __name__ == "__main__":
    main()
