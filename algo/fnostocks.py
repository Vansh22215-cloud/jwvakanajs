"""F&O STOCK FUTURES BOOK - the two stock setups that survived the backtest, traded through stock FUTURES.

  GAP & GO (gapgo:g0.4-c0.6-eod)  gap >= 0.4%, the first 30 min hold the gap, first-30-min volume >= 1.5x its
      20-day average, quiet 9:45-10:15 consolidation (<= 0.6x the first-30-min range), 5-min close beyond it in
      the gap direction (10:15-13:00). Stop: other side of the consolidation. Exit: stop or 15:15.
  S3 INSTITUTIONAL MOMENTUM (3R)  see stockscan.py.
Book: the FIRST 3 signals of the day (by time), one per stock. Costs 0.08% a trade (futures cost less).

  python -m algo.fnostocks report   -> results/fno_stocks_book.md (backtest, from the saved trade files)
  python -m algo.fnostocks paper    -> today's signals on live Kite candles, paper-recorded per futures lot
No real orders are ever placed."""
import io
import json
import math
import os
import sys
from datetime import timedelta

from pathlib import Path

import pandas as pd
import requests

from . import stockscan as ss
from .research import RESULTS
from .setups import scan_frame
from .stocks import stock_cost, universe

GAPGO = "gapgo:g0.4-c0.6-eod"
N_DAY = 3
PAPER_F = RESULTS / "stock_paper.json"
NOTIONAL = 500_000              # backtest rupee scale: one stock-futures lot is ~Rs 4.5-5.5 lakh (Nov 2026)


def tstat(x):
    return x.mean() / (x.std() + 1e-9) * math.sqrt(len(x))


def book(gap, s3, n=N_DAY):
    """gap: setups trades (gapgo variant), s3: stockscan trades. First n a day by entry time, one per stock."""
    cols = ["sym", "day", "year", "t_in", "t_out", "side", "pct", "px_in", "stop", "px_out", "why"]
    g = gap[gap.variant == GAPGO].rename(columns={"index": "sym"}) if len(gap) else pd.DataFrame(columns=cols)
    g = g.assign(strat="gap & go")
    s = s3[s3.strat.str.startswith("S3") & (s3.rr == 3)] if len(s3) else pd.DataFrame(columns=cols)
    s = s.assign(strat="S3 institutional")
    b = pd.concat([g.reindex(columns=cols + ["strat"]), s.reindex(columns=cols + ["strat"])])
    if b.empty:
        return b
    return b.sort_values("t_in").drop_duplicates(["sym", "day"]).groupby("day").head(n).reset_index(drop=True)


def signals(frames, nifty, sect, live=False):
    """Run both setups on 5-minute frames {sym: df}; nifty = NIFTY 5-minute (+ 'day').
    live=True: the last day is still running (signals up to its last completed candle, trades still open)."""
    if not frames:
        return book(pd.DataFrame(), pd.DataFrame())
    gap = []
    for sym, df in frames.items():
        df = df.copy()
        df["day"] = df.index.date
        gap += [r for r in scan_frame(sym, df, stock_cost, vol=True, live=live) if r["setup"] == "gapgo"]
    gap = pd.DataFrame(gap)
    snap = ss.snapshot_table(frames, sect, min_bars=13 if live else 60)
    last = max(df.index[-1].date() for df in frames.values())
    n30 = {d: g["close"].iloc[5] / g["open"].iloc[0] - 1 for d, g in nifty.groupby("day") if len(g) > 12}
    s3 = []
    for sym, df in frames.items():
        for d, b in ss.by_day(df).items():
            lv = live and d == last
            if (sym, d) in snap.index and len(b) >= (13 if lv else 70) and d in n30:
                s3 += [r for r in ss.s3_institutional(sym, d, b, snap.loc[(sym, d)], n30[d], live=lv) if r["rr"] == 3]
    return book(gap, pd.DataFrame(s3))


def report():
    gap = pd.read_parquet(RESULTS / "stock_setups_trades.parquet")
    s3 = pd.read_parquet(RESULTS / "stock_scanner_trades.parquet")
    b = book(gap, s3)
    b["rs"] = b.pct / 100 * NOTIONAL
    daily = b.groupby("day").rs.sum()
    eq = daily.cumsum()
    L = ["# F&O stock futures book - backtest (218 F&O stocks, Kite 5-minute, 2015 - Nov 2026)", "",
         __doc__.split("\n\n", 1)[1].split("\n  python")[0], "",
         f"Trades {len(b)} on {b.day.nunique()} days ({len(b) / b.day.nunique():.1f} a signal day), "
         f"avg {b.pct.mean():+.3f}% a trade after costs, t = {tstat(b.pct):+.1f}, win days {100 * (daily > 0).mean():.0f}%.", "",
         "| Part | Trades | Win % | Avg % | t | Years + |", "|---|---|---|---|---|---|"]
    for name, g in [("all", b)] + [(k, g) for k, g in b.groupby("strat")] + \
            [("longs", b[b.side > 0]), ("shorts", b[b.side < 0])]:
        yp = g.groupby("year").pct.sum()
        L.append(f"| {name} | {len(g)} | {100 * (g.pct > 0).mean():.0f} | {g.pct.mean():+.3f} | {tstat(g.pct):+.1f} | "
                 f"{(yp > 0).sum()}/{len(yp)} |")
    y = b.groupby("year").agg(n=("pct", "size"), avg=("pct", "mean"), rs=("rs", "sum"))
    L += ["", f"Per year, rupees at about Rs {NOTIONAL / 1e5:.0f} lakh of futures per trade (about 1 lot):", "",
          "| Year | Trades | Avg % | Rs |", "|---|---|---|---|"]
    L += [f"| {yr} | {int(r.n)} | {r.avg:+.3f} | {r.rs:+,.0f} |" for yr, r in y.iterrows()]
    L += ["", f"Worst day Rs {daily.min():+,.0f}, best day Rs {daily.max():+,.0f}, "
              f"max drawdown Rs {(eq - eq.cummax()).min():+,.0f}.", "",
          "Caveats: the universe is TODAY's F&O list (survivorship) - but shorts earn more than longs, the opposite",
          "of what survivorship would cause. Fills at the 5-min close; real slippage on breakouts can be higher.",
          "2023, 2025 and 2026 are weaker years; S3 alone was about flat in 2026 (gap & go still +0.13% a trade).",
          "Since Aug 2026 most stock 5-min candles end at 15:10 - trades then exit at the last candle."]
    (RESULTS / "fno_stocks_book.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


def _nfo(k):
    return pd.read_csv(io.StringIO(requests.get("https://api.kite.trade/instruments/NFO", headers=k.h, timeout=60).text))


def atm_option(nfo, sym, side, spot, today, itm=0):
    """1 lot of the stock's option in the trade's direction (CALL for long, PUT for short), `itm` strikes in the money
    (0 = at the money); the nearest expiry at least 3 days away. -> (tradingsymbol, token, lot) or None"""
    o = nfo[(nfo.name == sym) & (nfo.segment == "NFO-OPT") & (nfo.instrument_type == ("CE" if side > 0 else "PE"))].copy()
    if o.empty:
        return None
    o["expiry"] = pd.to_datetime(o["expiry"]).dt.date
    o = o[o.expiry >= today + timedelta(days=3)]
    if o.empty:
        return None
    o = o[o.expiry == o.expiry.min()].sort_values("strike").reset_index(drop=True)
    j = int((o.strike - spot).abs().argmin()) - itm * (1 if side > 0 else -1)
    r = o.iloc[min(max(j, 0), len(o) - 1)]
    return r.tradingsymbol, int(r.instrument_token), int(r.lot_size)


ITM = 1     # 4 Dec review on real captured option prices: 1-ITM +Rs 20.1k vs ATM +Rs 15.5k on the same 9 signals


def _futures(k, today, nfo=None):
    nfo = _nfo(k) if nfo is None else nfo
    fut = nfo[nfo.segment == "NFO-FUT"].copy()
    fut["expiry"] = pd.to_datetime(fut["expiry"]).dt.date
    fut = fut[fut.expiry >= today].sort_values("expiry").drop_duplicates("name")
    return dict(zip(fut.name, fut.lot_size)), dict(zip(fut.name, fut.tradingsymbol))


def _clean(df, today, cutoff=None):
    df = df[(df.index.time >= pd.Timestamp("09:15").time()) & (df.index.time <= pd.Timestamp("15:25").time())]
    df = df[(df[["open", "high", "low", "close"]] > 0).all(axis=1)]
    df = df[df.index.date <= today]
    return df[df.index + timedelta(minutes=5) <= cutoff] if cutoff is not None else df


def _frames(k, today, cutoff=None, cache=None):
    """45 days of 5-minute candles per F&O stock up to today; cutoff = keep only candles complete by then.
    cache (dict, used by algo/stocksloop.py): the first call stores each stock's history BEFORE today; later calls
    fetch only today's candles and append them, so a re-scan right after a bar close is ~1 request per stock."""
    frames = {}
    hist = None if cache is None else cache.setdefault("hist", {})
    if cache is not None and "uni" not in cache:
        cache["uni"] = universe(k)
    uni = cache["uni"] if cache is not None else universe(k)
    for sym, tok in uni.items():
        try:
            if hist is not None and sym in hist:
                raw = pd.concat([hist[sym], k.candles(tok, "5minute", today, today)])
                raw = raw[~raw.index.duplicated(keep="last")].sort_index()
            else:
                raw = k.candles(tok, "5minute", today - timedelta(days=45), today)
                if hist is not None:
                    hist[sym] = raw[raw.index.date < today]
            df = _clean(raw, today, cutoff)
        except Exception as e:
            print(sym, "failed", str(e)[:60], flush=True)
            continue
        if len(df) > 300 and df.index[-1].date() == today:
            frames[sym] = df
    nifty = _clean(k.candles(256265, "5minute", today - timedelta(days=10), today), today, cutoff)
    nifty["day"] = nifty.index.date
    return frames, nifty


ALERT_F = RESULTS / "stock_alerts.json"
# Alert freshness (owner order 12 Dec, after the late-alert audit): algo/atlas/live/freshness.py + config/atlas/freshness.yaml
from .atlas.live import freshness as FR  # noqa: E402


def ban_list():
    """NSE F&O ban list for today (no NEW positions allowed in these). Idea taken from
    bhavesh0009/options-day-trader-agent. None if the list is unknown (audit B09: a failed or blocked fetch used to
    read as 'nothing banned')."""
    try:
        r = requests.get("https://nsearchives.nseindia.com/content/fo/fo_secban.csv", timeout=20,
                         headers={"User-Agent": "Mozilla/5.0"})
        lines = r.text.splitlines()
        if r.status_code != 200 or not lines or "<" in r.text[:200]:
            return None
        out = set()
        for line in lines[1:]:
            parts = [x.strip().upper() for x in line.split(",")]
            if len(parts) >= 2 and parts[1]:
                out.add(parts[1])
        return out
    except Exception:
        return None


def live(cache=None, k=None):
    """Intraday checkpoint: alert NEW entries of the stock futures book (first 3 of the day) and exits of alerted ones.
    cache/k: reused across calls by the bar-close loop (algo/stocksloop.py); the trading rules are identical."""
    from .live import kite, now, tell
    k = k or kite()
    t_now = now()
    today = t_now.date()
    if cache is not None and cache.get("day") != today:
        cache.clear()
        cache["day"] = today
    if cache is not None and "nfo" in cache:
        nfo, (lots, contract) = cache["nfo"], cache["fut"]
    else:
        nfo = _nfo(k)
        lots, contract = _futures(k, today, nfo)
        if cache is not None:
            cache["nfo"], cache["fut"] = nfo, (lots, contract)
    frames, nifty = _frames(k, today, cutoff=t_now, cache=cache)
    try:                                   # market snapshot for Claude's own paper trader (algo/claude_trader.py)
        from .market_snap import write as snap_write
        snap_write(frames, nifty, pd.Timestamp(t_now), ban_list() or ())
    except Exception as e:
        print("market snapshot failed:", str(e)[:80], flush=True)
    b = signals(frames, nifty, ss.sectors(), live=True)
    b = b[b.day == today] if len(b) else b
    try:
        st = json.loads(ALERT_F.read_text())
    except FileNotFoundError:
        st = {}
    except (OSError, ValueError) as e:     # audit B10: an unreadable state used to mean 'nothing alerted yet' -> repeats
        tell(f"⚠️ Stock alerts paused: {ALERT_F.name} is unreadable ({str(e)[:60]}). No new alerts until it is fixed, "
             f"so today's alerts are not sent twice.")
        raise RuntimeError(f"unreadable alert state {ALERT_F}") from e
    day = st.setdefault(str(today), {})
    banned = ban_list()
    ban_note = "\n⚠️ Today's F&O ban list is unknown (NSE unreachable) - check the option is not banned." \
        if banned is None else ""
    banned = banned or set()
    from .mis_book import MIS_FROM
    mis_on = str(today) >= MIS_FROM
    for r in b.itertuples():
        if r.sym in banned and r.sym not in day and not mis_on:
            day[r.sym] = dict(strat=r.strat, side=int(r.side), px_in=r.px_in, stop=r.stop, t_in=str(r.t_in),
                              exited=True, alerted=str(t_now), missed=True, banned=True)
            tell(f"🚫 {r.sym} signal ({r.strat}, {pd.Timestamp(r.t_in):%H:%M}) - SKIP: the stock is in today's "
                 f"F&O ban, no new option positions are allowed.")
            continue
        lot, fut = int(lots.get(r.sym, 0)), contract.get(r.sym, r.sym)
        risk = abs(r.px_in - r.stop)
        if r.sym not in day and r.why in ("stop", "target"):
            day[r.sym] = dict(strat=r.strat, side=int(r.side), px_in=r.px_in, stop=r.stop, t_in=str(r.t_in),
                              exited=True, alerted=str(t_now), missed=True)
            tell(chat=False, text=f"missed (already over before this scan): {r.sym} {r.strat} {pd.Timestamp(r.t_in):%H:%M} -> {r.why}")
            continue
        if r.sym not in day:
            tgt = r.px_in + r.side * 3 * risk if r.strat.startswith("S3") else None
            leg = atm_option(nfo, r.sym, r.side, r.px_in, today, itm=ITM)
            opt_line, used = "", sum(x.get("opt_invested", 0) for x in day.values() if x.get("opt_fits") and not x["exited"])
            from .live import fund_now
            free = fund_now(before=today) - used - _used_by_index_trades(pd.Timestamp(t_now))
            rec = dict(strat=r.strat, side=int(r.side), px_in=r.px_in, stop=r.stop, t_in=str(r.t_in), exited=False,
                       alerted=str(t_now))
            px_now = float(frames[r.sym]["close"].iloc[-1]) if r.sym in frames and len(frames[r.sym]) else None
            status = FR.classify(r.t_in, t_now)
            late = FR.header(status, r.t_in, t_now, int(r.side), float(r.px_in), px_now)
            rec.update(alert_timestamp=str(t_now), lag_seconds=round(FR.lag_seconds(r.t_in, t_now)),
                       price_at_alert=px_now, execution_status=status)
            if status == FR.STALE:                 # information only: no sizing, nothing for the account, no paper entry
                leg, mis_on_here = None, False
                rec.update(opt_fits=False, real_fits=False, mis_fits=False)
            else:
                mis_on_here = mis_on
            if leg:
                osym, _, olot = leg
                try:
                    ltp = k.ltp(["NFO:" + osym])["NFO:" + osym]
                except Exception:
                    ltp = None
                from .live import real_fund
                real_free = real_fund() - sum(x.get("real_invested", 0) for x in day.values()
                                              if x.get("real_fits") and not x["exited"])
                if ltp and ITM and ltp * olot > real_free:            # 1-ITM does not fit the real balance -> ATM
                    alt = atm_option(nfo, r.sym, r.side, r.px_in, today, itm=0)
                    try:
                        alt_ltp = k.ltp(["NFO:" + alt[0]])["NFO:" + alt[0]] if alt else None
                    except Exception:
                        alt_ltp = None
                    if alt_ltp:
                        (osym, _, olot), ltp = alt, alt_ltp
                if ltp:
                    from .live import day_pnl, loss_caps, sl_order
                    inv = ltp * olot
                    fits = inv <= free and day_pnl() > -loss_caps()[1]
                    rec.update(opt=osym, opt_invested=round(inv), opt_fits=fits)
                    row = nfo[nfo.tradingsymbol == osym].iloc[0]
                    strike, typ = float(row.strike), row.instrument_type
                    exp = pd.to_datetime(row.expiry)
                    from .live import real_line
                    real_used = sum(x.get("real_invested", 0) for x in day.values() if x.get("real_fits") and not x["exited"])
                    rl, rfits, rinv = real_line(ltp, olot, real_used)
                    rec.update(real_fits=rfits, real_invested=round(rinv))
                    opt_line = (f"\n\n💹 <b>OPTION: {strike:g} {typ} · {exp:%d %b}</b>\n\n"
                                f"- Entry: ₹{ltp:,.2f}\n- Qty: {olot}\n- Investment: ₹{inv:,.0f}" + rl + ban_note)
            if mis_on_here:
                opt_line = mis_alert(r, rec, day, tgt)
            if status == FR.STALE:
                opt_line = "\n\n❌ <b>Not for your account</b> - stale signal (too late to enter). Skip."
            day[r.sym] = rec
            name = {"gap & go": "Gap & Go", "S3 institutional": "Institutional Momentum"}.get(r.strat, r.strat)
            tell(late + f"{'🟢 BUY' if r.side > 0 else '🔻 SELL'} <b>{r.sym}</b> | {name} ({pd.Timestamp(r.t_in):%H:%M})\n\n"
                 f"📈 Stock Entry: ₹{r.px_in:,.2f}"
                 + (opt_line or "\n\n(no option listed for this stock)")
                 + f"\n\n📉 Also exit if {r.sym} {'falls below' if r.side > 0 else 'rises above'} ₹{r.stop:,.2f}"
                 + (f" · target ₹{tgt:,.2f}" if tgt else "")
                 + "\n⏰ Exit by 3:15 PM")
        a = day[r.sym]
        if not a["exited"] and r.why in ("stop", "target"):
            a["exited"] = True
            rs = r.pct / 100 * r.px_in * lot
            tell(f"🔴 <b>EXIT {r.sym}</b> - stock hit its {r.why} (₹{r.px_out:,.2f})\n"
                 + (f"👉 Square off now: {'SELL' if a['side'] > 0 else 'BUY'} {a['mis_qty']} {r.sym} (MIS) at market"
                    if a.get("mis_qty") and a.get("mis_fits") else
                    f"👉 SELL {a['opt']} now at market" if a.get("opt") and a.get("real_fits", a.get("opt_fits"))
                    else "Signal closed (it was not for your account)"))
    ALERT_F.write_text(json.dumps(st, indent=1, default=str))
    print(f"{t_now:%H:%M} {len(frames)} stocks, {len(b)} book trade(s) today", flush=True)


def mis_alert(r, rec, day, tgt):
    """Alert block for the owner's REAL account: the stock as intraday cash (Zerodha MIS). Updates rec."""
    from .live import real_fund, tick, day_pnl, loss_caps
    from .mis_book import mis_size, MAX_OPEN
    rf = real_fund()
    qty, notional, margin, risk = mis_size(r.px_in, r.stop, rf)
    open_n = sum(1 for x in day.values() if x.get("mis_fits") and not x["exited"])
    used = sum(x.get("mis_margin", 0) for x in day.values() if x.get("mis_fits") and not x["exited"])
    why = ("position too small" if qty < 1 else f"{MAX_OPEN} MIS trades already open" if open_n >= MAX_OPEN else
           f"needs ₹{margin:,.0f} margin, ₹{rf - used:,.0f} free" if margin > rf - used else
           "today's 10% loss limit reached" if day_pnl() <= -loss_caps()[1] else "")
    rec.update(mis_qty=qty, mis_margin=round(margin), mis_fits=not why, mis_risk=round(risk),
               real_fits=not why, real_invested=round(margin))
    if why:
        return f"\n\n❌ <b>Not for your account</b> - {why}. Skip."
    act = "BUY" if r.side > 0 else "SELL (short)"
    return (f"\n\n🏦 <b>INTRADAY (MIS): {act} {qty} shares</b>\n- Position: ₹{notional:,.0f} · margin ~₹{margin:,.0f}\n"
            f"\n🛑 <b>Stop-loss (Kite SL-M, MIS):</b> {'SELL' if r.side > 0 else 'BUY'} {qty} · trigger ₹{tick(r.stop):,.2f}\n"
            f"💰 Risk: ~₹{risk:,.0f} with costs (max 5% of your ₹{rf:,.0f})"
            + (f"\n🎯 Target: ₹{tick(tgt):,.2f}" if tgt else ""))


def mis_legs(rows, frames, alerts, today):
    """Paper: each stock signal as intraday cash (MIS) sized like the alert. Entry = first 5-min open after the alert
    reached the owner; exit = the signal's exit price. At most MAX_OPEN open, no new trade after -10% on the day."""
    from .live import real_fund
    from .mis_book import mis_size, mis_charges, SLIP, MAX_OPEN
    rf = real_fund()
    open_ = []
    day_closed = []
    for r in sorted(rows, key=lambda x: x["t_in"]):
        if not taken(r):
            r["mis"] = dict(note=f"{r['execution_status']} - not taken", fits=False)
            continue
        a = alerts.get(r["sym"], {})
        side = 1 if r["side"] == "LONG" else -1
        t_alert = pd.Timestamp(a.get("alerted") or (pd.Timestamp(r["t_in"]) + timedelta(minutes=5)))
        t_out = pd.Timestamp(r["t_out"])
        c = frames.get(r["sym"])
        after = c[c.index >= t_alert] if c is not None else None
        if after is None or after.empty or after.index[0] >= t_out:
            r["mis"] = dict(note="signal over before the alert - not taken", fits=False)
            continue
        t_in = after.index[0]
        entry = float(after["open"].iloc[0])
        if (entry - r["stop"]) * side <= 0:
            r["mis"] = dict(note="price already beyond the stop at the alert - not taken", fits=False)
            continue
        qty, notional, margin, risk = mis_size(entry, r["stop"], rf)
        open_ = [x for x in open_ if x > t_in]
        lost = sum(p for tx, p in day_closed if tx <= t_in)
        why = ("position too small" if qty < 1 else f"{MAX_OPEN} already open" if len(open_) >= MAX_OPEN else
               "10% daily loss reached" if lost <= -0.10 * rf else "")
        e, x = entry * (1 + SLIP * side), r["px_out"] * (1 - SLIP * side)
        buy, sell = (e, x) if side > 0 else (x, e)
        pnl = (x - e) * side * qty - mis_charges(buy * qty, sell * qty) if qty else 0.0
        if not why:
            open_.append(t_out)
            day_closed.append((t_out, pnl))
        r["mis"] = dict(qty=qty, t_entry=str(t_in), entry=round(entry, 2), exit=round(r["px_out"], 2),
                        notional=round(notional), margin=round(margin), risk=round(risk), pnl=round(pnl),
                        fits=not why, note=why)
    return rows


def _used_by_index_trades(at):
    """Fund tied up at time 'at' by open index-option paper trades (premium paid; condor: its max loss)."""
    from .live import load_book
    used = 0.0
    for t in load_book():
        if t.get("shadow"):
            continue
        o, c = pd.Timestamp(t.get("opened", t["day"])), pd.Timestamp(t["closed"]) if t.get("closed") else None
        if o <= at and (c is None or c > at):
            used += t.get("maxloss", 0) if t["strat"] == "condor" else t.get("entry", 0) * t.get("lot", 0)
    return used


def option_legs(k, nfo, rows, today, alerts):
    """Trade each stock signal through 1 lot of its option (1-ITM, or the ATM the alert fell back to), with the owner's fund.
    Entry: first 5-min candle after the alert reached the owner (or after the signal candle closed);
    exit: that option's candle when the stock trade exited (stop / target / 15:15). Real Kite option candles."""
    from . import options as O
    from .live import fund_now
    fund0 = fund_now(before=today)
    open_legs = []
    for r in sorted(rows, key=lambda x: x["t_in"]):
        if not taken(r):
            r["opt"] = dict(note=f"{r['execution_status']} - not taken", fits=False)
            continue
        a = alerts.get(r["sym"], {})
        t_alert = pd.Timestamp(a.get("alerted") or (pd.Timestamp(r["t_in"]) + timedelta(minutes=5)))
        t_exit = pd.Timestamp(r["t_out"])
        leg = atm_option(nfo, r["sym"], 1 if r["side"] == "LONG" else -1, r["px_in"], today, itm=ITM)
        if a.get("opt") and leg and a["opt"] != leg[0]:                # use the contract the alert actually sent
            hit = nfo[nfo.tradingsymbol == a["opt"]]
            if len(hit):
                leg = (a["opt"], int(hit.instrument_token.iloc[0]), int(hit.lot_size.iloc[0]))
        if not leg:
            r["opt"] = dict(note="no option listed")
            continue
        sym, tok, lot = leg
        try:
            c = k.candles(tok, "5minute", today, today)
        except Exception as e:
            r["opt"] = dict(sym=sym, note=f"no option candles ({str(e)[:40]})")
            continue
        after = c[c.index >= t_alert]
        if after.empty or after.index[0] >= t_exit:
            r["opt"] = dict(sym=sym, note="stock trade was over before the alert - not taken")
            continue
        from .live import cap_price, paper_fill
        entry = paper_fill(float(after["open"].iloc[0]), 1)              # audit B13: spread + 1 tick on paper fills
        cap_px = cap_price(entry, lot, 0.05 * fund0)                # GOAL.md loss cap on the option, net of costs
        held = c[(c.index > after.index[0]) & (c.index <= t_exit)]
        hit = held[held["low"] <= cap_px]
        if len(hit):
            b0 = hit.iloc[0]
            exit_, t_exit = (cap_px if b0["open"] >= cap_px else float(b0["open"])), hit.index[0]
            r["opt_cap_hit"] = True
        else:
            exit_ = float(c[c.index <= t_exit]["close"].iloc[-1])
        exit_ = paper_fill(exit_, -1)
        invested = entry * lot
        t_in = after.index[0]
        open_legs = [x for x in open_legs if x[1] > t_in]
        free = fund0 - sum(x[0] for x in open_legs) - _used_by_index_trades(t_in)
        fits = invested <= free
        if fits:
            open_legs.append((invested, t_exit))
        pnl = (exit_ - entry) * lot - O.charges(invested, exit_ * lot, 2)
        r["opt"] = dict(sym=sym, lot=lot, t_entry=str(t_in), entry=round(entry, 2), t_exit=str(t_exit),
                        exit=round(exit_, 2), invested=round(invested), pnl=round(pnl), fits=bool(fits),
                        free_fund=round(free), note="" if fits else f"needs ₹{invested:,.0f}, only ₹{free:,.0f} free")
    return rows


def capture_stock_options(k, nfo, rows, today, width=3):
    """Save today's 5-min candles of each signalled stock's options (ATM +- width strikes, CE and PE, nearest
    expiry >= 3 days) -> data/options/stocks/<day>_<SYM>.parquet. Builds the real-price history needed to test
    strike choice / option exits for the stock strategies."""
    out_dir = Path(__file__).resolve().parent.parent / "data" / "options" / "stocks"
    out_dir.mkdir(parents=True, exist_ok=True)
    for r in rows:
        o = nfo[(nfo.name == r["sym"]) & (nfo.segment == "NFO-OPT")].copy()
        if o.empty:
            continue
        o["expiry"] = pd.to_datetime(o["expiry"]).dt.date
        o = o[o.expiry >= today + timedelta(days=3)]
        if o.empty:
            continue
        o = o[o.expiry == o.expiry.min()]
        strikes = sorted(o.strike.unique(), key=lambda x: abs(x - r["px_in"]))[: 2 * width + 1]
        frames = []
        for x in o[o.strike.isin(strikes)].itertuples():
            try:
                c = k.candles(int(x.instrument_token), "5minute", today, today)
            except Exception:
                continue
            if len(c):
                frames.append(c.assign(sym=x.tradingsymbol, strike=x.strike, type=x.instrument_type, expiry=x.expiry))
        if frames:
            pd.concat(frames).to_parquet(out_dir / f"{today}_{r['sym']}.parquet")


def execution(rows, alerts, frames, replay=False):
    """Alert timing + execution status on each paper row. `rupees` stays the SIGNAL-PRICE figure (theoretical, 1 futures
    lot at px_in: rupees_basis says so); realistic P&L lives only in the MIS / option legs, which fill at the first bar
    AFTER the alert and are not taken for STALE_SKIPPED or NO_ALERT rows."""
    for x in rows:
        x["rupees_basis"] = "signal price, 1 futures lot (theoretical - not a fill)"
        a = alerts.get(x["sym"], {})
        sent = a.get("alerted")
        if not sent:
            x.update(alert_timestamp=None, lag_seconds=None, price_at_alert=None,
                     execution_status=FR.ON_TIME if replay else "NO_ALERT")
            continue
        st = a.get("execution_status") or FR.classify(x["t_in"], sent)
        c = frames.get(x["sym"])
        after = c[c.index >= pd.Timestamp(sent)] if c is not None else None
        px = float(after["open"].iloc[0]) if after is not None and len(after) else a.get("price_at_alert")
        x.update(alert_timestamp=str(sent), lag_seconds=round(FR.lag_seconds(x["t_in"], sent)), price_at_alert=px,
                 execution_status=st)
    return rows


def taken(r) -> bool:
    return r.get("execution_status", FR.ON_TIME) in (FR.ON_TIME, FR.LATE)


def paper(day=None):
    """day (YYYY-MM-DD) replays a past day - for checks; the record is only written for real days."""
    from datetime import date
    from .live import kite, now, tell
    k = kite()
    replay = day is not None
    today = date.fromisoformat(day) if replay else now().date()
    nfo = _nfo(k)
    lots, contract = _futures(k, today, nfo)
    frames, nifty = _frames(k, today)
    b = signals(frames, nifty, ss.sectors())
    b = b[b.day == today] if len(b) else b
    rows = []
    for r in b.itertuples():
        lot = int(lots.get(r.sym, 0))
        rs = r.pct / 100 * r.px_in * lot
        rows.append(dict(day=str(today), strat=r.strat, sym=r.sym, contract=contract.get(r.sym), lot=lot,
                         side="LONG" if r.side > 0 else "SHORT", t_in=str(r.t_in), t_out=str(r.t_out), px_in=round(r.px_in, 2),
                         stop=round(r.stop, 2), px_out=round(r.px_out, 2), exit=r.why, pct=round(r.pct, 3),
                         rupees=round(rs)))
    try:
        alerts = json.loads(ALERT_F.read_text()).get(str(today), {})
    except Exception:
        alerts = {}
    rows = execution(rows, alerts, frames, replay)
    rows = option_legs(k, nfo, rows, today, alerts)
    rows = mis_legs(rows, frames, alerts, today)
    try:
        capture_stock_options(k, nfo, rows, today)
    except Exception as e:
        print("stock option capture failed:", str(e)[:80])
    try:                                    # the stock's own 5-min candles: prices Claude's paper book (claude_book.py)
        out_dir = Path(__file__).resolve().parent.parent / "data" / "options" / "stocks"
        out_dir.mkdir(parents=True, exist_ok=True)
        try:                                # + every stock Claude's own paper trader touched today
            import csv
            since = str(today - timedelta(days=20))          # also positions Claude may still be carrying (CNC)
            ct = [x for x in csv.DictReader(open(RESULTS / "claude_trades.csv")) if x["time_ist"][:10] >= since]
            extra = {x["instrument"] for x in ct if "|" not in x["instrument"]}
        except Exception:
            extra = set()
        for sym in {x["sym"] for x in rows} | extra:
            if sym in frames:
                f = frames[sym]
                f[pd.Index(f.index).date == today].to_parquet(out_dir / f"{today}_{sym}_EQ.parquet")
    except Exception as e:
        print("stock candle save failed:", str(e)[:80])
    if replay:
        print(f"REPLAY {today}: {len(frames)} stocks scanned, {len(rows)} trade(s), Rs {sum(x['rupees'] for x in rows):+,}")
        for x in rows:
            print(x)
        return
    try:
        old = json.loads(PAPER_F.read_text())
    except Exception:
        old = []
    old = [x for x in old if x["day"] != str(today)] + rows
    PAPER_F.write_text(json.dumps(old, indent=1))
    tot = sum(x["rupees"] for x in rows)
    lines = [f"{x['strat']}: {x['side']} {x['contract']} x{x['lot']} in {x['px_in']} @ {x['t_in'][11:16]}, "
             f"stop {x['stop']}, out {x['px_out']} ({x['exit']}) -> Rs {x['rupees']:+,}" for x in rows]
    alltime = sum(x["rupees"] for x in old)
    tell(chat=False, text=f"F&O stock signals {today}, SIGNAL-PRICE figure (1 futures lot at the signal price - theoretical, "
         f"not fills; realistic P&L = the MIS/option legs): {len(rows)} signal(s), Rs {tot:+,} today, Rs {alltime:+,} since start "
         f"({len(frames)} stocks scanned)\n" + ("\n".join(lines) if lines else "no signal today"))


def dump(day=None, keep=20):
    """Save the day's 5-min candles of every F&O stock + NIFTY (with `keep` days of history) for an honest
    candle-by-candle replay (algo/claude_replay.py). -> data/replay/<day>_5m.parquet"""
    from datetime import date
    from .live import kite, now
    k = kite()
    today = date.fromisoformat(day) if day else now().date()
    frames, nifty = _frames(k, today)
    out = []
    for sym, df in list(frames.items()) + [("NIFTY", nifty.drop(columns=["day"], errors="ignore"))]:
        df = df[pd.Index(df.index).date > today - timedelta(days=keep * 7 // 5 + 4)].copy()
        df["sym"] = sym
        out.append(df)
    d = Path(__file__).resolve().parent.parent / "data" / "replay"
    d.mkdir(parents=True, exist_ok=True)
    A = pd.concat(out)
    A.index.name = "time"
    A.reset_index().to_parquet(d / f"{today}_5m.parquet", index=False)
    try:
        (d / f"{today}_ban.json").write_text(json.dumps(sorted(ban_list())))
    except Exception:
        pass
    print(f"dump {today}: {len(frames)} stocks, {len(A)} candles")


if __name__ == "__main__":
    {"report": report, "paper": paper, "live": live, "dump": dump}[sys.argv[1]](*sys.argv[2:])
