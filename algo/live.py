"""Live paper trader for Playbook v1 + daily capture of REAL intraday option prices. Never places orders.

  python -m algo.live condor     ~9:17 on expiry day: calm-day check -> paper iron condor (+ Telegram signal)
  python -m algo.live trend      13:30-15:15 on expiry day / day before: afternoon-trend signal, stop watch, exit
  python -m algo.live close      15:26: close open paper trades at live prices, write the day's summary
  python -m algo.live capture    15:35: save today's 1-minute candles of near-expiry NIFTY/BANKNIFTY options
  python -m algo.live demand     hourly 10:16-15:16: NIFTY 60-min demand-zone reversal (multi-day call option)

The Kite access token comes from KITE_ACCESS_TOKEN (the login workflow stores it, encrypted, for the day)."""
import io
import json
import math
import os
import sys
import time as _time
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from . import options as O
from .kite import INDICES, Kite

ROOT = Path(__file__).resolve().parent.parent
PAPER_F = ROOT / "results" / "paper_trades.json"
LOG_F = ROOT / "results" / "paper_log.md"
OPT_DIR = ROOT / "data" / "options"
IST = timezone(timedelta(hours=5, minutes=30))
QUOTE_SYM = {"NIFTY": "NSE:NIFTY 50", "BANKNIFTY": "NSE:NIFTY BANK", "INDIAVIX": "NSE:INDIA VIX", "SENSEX": "BSE:SENSEX"}
START_FUND = 48_000.0                   # the paper fund ATLAS started with (Nov 2026)
CAPITAL = 25_271.35                     # owner, 11 Dec 2026: ATLAS's paper fund is reset to Rs 25,271.35 from FUND_RESET_DAY,
FUND_RESET_DAY = "2026-12-14"           # whatever it was before (it stood at Rs 57,297). Loss caps below follow it.
LOT_UNIT = 48_000.0                     # lot scaling unchanged: 1 lot per Rs 48,000 of fund (so 1 lot at Rs 25,271)
CONDOR_M, CONDOR_W = 1.2, 4                 # chosen by the real-price walk-forward for 2026
TREND_MOVE = 0.012                          # filter (6 Dec, owner-approved): >= 1.2% move; 0.9-1.2% lost in 2023-26
                                            # (results/trendfut.md). Was 0.9% (30 Nov), 0.6% before that.
MAX_LOSS_TRADE = 0.05 * CAPITAL            # GOAL.md: planned loss per trade <= 5% of the fund (Rs 1,264 from 14 Dec)
MAX_LOSS_DAY = 0.10 * CAPITAL              # GOAL.md: no new trades once today's losses reach 10% (Rs 2,527 from 14 Dec)


def loss_caps(day=None):
    """Audit B08 (owner-approved 14 Dec): GOAL.md caps follow the fund at the start of `day` (default today):
    (5% per trade, 10% per day). MAX_LOSS_TRADE / MAX_LOSS_DAY stay as the reset-day reference values."""
    f = fund_now(before=str(day or now().date()))
    return 0.05 * f, 0.10 * f


def day_pnl(day=None):
    day = str(day or now().date())
    return sum(t.get("pnl", 0) for t in load_book()
               if t.get("status") == "closed" and not t.get("shadow") and str(t.get("closed", ""))[:10] == day)


BRAKE_N = 10                               # drawdown brake (30 Nov): money only while the last 10 trades are net positive


def brake():
    """(on?, net of the last BRAKE_N closed trend/demand trades - real AND paper-only ones)."""
    closed = sorted((t for t in load_book() if t["strat"] in ("trend", "demand") and t.get("status") == "closed"),
                    key=lambda t: str(t.get("closed")))[-BRAKE_N:]
    net = sum(t.get("pnl", 0) for t in closed)
    return len(closed) >= BRAKE_N and net <= 0, net


MAX_LOTS = 3                               # scaling (30 Nov): 1 lot per Rs 48,000 of fund, at most 3 until live results confirm


def fund_now(before=None):
    """Starting fund + every realised paper P&L (index options + stock signals that fitted the fund: options before
    MIS_FROM, intraday cash MIS from then).
    before: only P&L booked before that date (YYYY-MM-DD) - the fund available at the start of a day.
    From FUND_RESET_DAY (owner, 11 Dec 2026) the fund restarts at CAPITAL and only P&L booked from that day counts;
    days before it keep the old record (START_FUND + P&L)."""
    reset = before is None or str(before)[:10] >= FUND_RESET_DAY
    base = CAPITAL if reset else START_FUND

    def ok(d):
        d = str(d)[:10]
        return (before is None or d < str(before)) and (not reset or d >= FUND_RESET_DAY)
    idx = sum(t.get("pnl", 0) for t in load_book()
              if t.get("status") == "closed" and not t.get("shadow") and ok(t.get("closed", "")))
    try:
        st = json.loads((ROOT / "results" / "stock_paper.json").read_text())
    except Exception:
        st = []
    from .mis_book import counted
    stk = sum(counted(x)[1].get("pnl", 0) for x in st if counted(x)[1].get("fits") and ok(x["day"]))
    return base + idx + stk


def lots_now():
    return min(MAX_LOTS, max(1, int(fund_now() // LOT_UNIT)))


def real_fund():
    """The owner's REAL account balance (config/fund.json) - alerts are sized to it; the paper record is not."""
    try:
        return float(json.loads((ROOT / "config" / "fund.json").read_text())["real_fund"])
    except Exception:
        return CAPITAL


def real_line(entry, qty, already_used=0.0):
    """Alert lines for the owner's real account: fits? + Zerodha SL order at a 5%-of-balance loss cap."""
    rf = real_fund()
    cap = 0.05 * rf
    inv = entry * qty
    free = rf - already_used
    if inv > free:
        return (f"\n\n❌ <b>Not for your account</b> - needs ₹{inv:,.0f}, your free balance is ₹{free:,.0f}. Skip.",
                False, inv)
    floor = cap_price(entry, qty, cap)                 # worst fill (the limit) still loses <= cap after costs
    trig, lim = sl_order(max(floor / 0.97, floor + 0.10) + 0.049)
    return (f"\n\n🛑 <b>Stop-loss (Kite SL order):</b> trigger ₹{trig:,.2f} · limit ₹{lim:,.2f}\n"
            f"💰 Risk: ~₹{(entry - trig) * qty:,.0f}, at most ₹{cap:,.0f} with costs (5% of your ₹{rf:,.0f})\n"
            f"💵 Capital left: ₹{free - inv:,.0f}", True, inv)


def cap_price(entry, qty, cap):
    """Option price at which selling a bought option loses `cap` rupees NET of all charges (2 orders) - the loss cap
    must hold after costs (4 Dec: a stop at entry - cap/qty lost Rs 2,483 against a Rs 2,400 cap)."""
    px = entry - cap / qty
    for _ in range(4):
        px = entry - (cap - O.charges(entry * qty, max(px, 0.05) * qty, 2)) / qty
    return max(0.05, px)


PAPER_HALF_SPREAD = 0.0025                  # audit B13: half of a 0.5% bid-ask spread, paid on every paper fill


def paper_fill(ltp, side):
    """Audit B13 (owner-approved 14 Dec): the paper price of an option order. side +1 buy, -1 sell: half the spread
    plus 1 tick against us, so paper P&L is not better than a real market order."""
    return tick(ltp * (1 + side * PAPER_HALF_SPREAD) + side * 0.05)


def trade_cap(t):
    """The rupee loss cap fixed when trade t opened (audit B08); older trades: 5% of the reset fund per lot."""
    return t.get("cap") or MAX_LOSS_TRADE * t.get("lots", 1)


def tick(x):
    return max(0.05, round(round(x / 0.05) * 0.05, 2))


def sl_order(stop_px):
    """Zerodha SL (stop-loss limit) SELL order for a bought option: trigger at the stop, limit ~3% lower (min 2 ticks)
    so the order still fills in a fast fall."""
    trig = tick(stop_px)
    return trig, tick(min(trig - 0.10, trig * 0.97))


def tag(t):
    return "🧪 <b>PAPER-ONLY</b> (brake on - don't trade this one) · " if t.get("shadow") else ""


def may_open():
    """Daily loss limit (GOAL.md rule 3)."""
    p, cap_day = day_pnl(), loss_caps()[1]
    if p <= -cap_day:
        tell(f"🛑 Daily loss limit reached (₹{p:+,.0f} ≤ -₹{cap_day:,.0f}) - no new trades today.")
        return False
    return True


def now():
    return datetime.now(IST).replace(tzinfo=None)


# ----------------------------------------------------------------------------- Kite helpers
class Live(Kite):
    def ltp(self, symbols):
        d = self._get("/quote/ltp", {"i": list(symbols)})
        return {k: v["last_price"] for k, v in d.items()}

    def instruments(self, exchange="NFO"):
        r = requests.get(f"https://api.kite.trade/instruments/{exchange}", headers=self.h, timeout=60)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text))
        names = ["SENSEX"] if exchange == "BFO" else ["NIFTY", "BANKNIFTY"]
        df = df[df["name"].isin(names) & (df["segment"] == f"{exchange}-OPT")]
        df["expiry"] = pd.to_datetime(df["expiry"]).dt.date
        return df

    def token(self, symbol):
        """Kite instrument token of a quote symbol such as 'BSE:SENSEX' (from the full quote)."""
        return int(self._get("/quote", {"i": [symbol]})[symbol]["instrument_token"])


def kite():
    return Live(os.environ["KITE_ACCESS_TOKEN"].strip())


def nearest_expiry(inst, index, d):
    e = sorted(x for x in inst[inst["name"] == index]["expiry"].unique() if x >= d)
    return e[0] if e else None


HOLIDAYS_F = ROOT / "config" / "nse_holidays.json"


def nse_holidays(year):
    """Weekday NSE trading holidays of `year` (config/nse_holidays.json), or None if that year is not listed."""
    try:
        days = json.loads(HOLIDAYS_F.read_text()).get(str(year))
    except (OSError, ValueError):
        days = None
    return None if days is None else {date.fromisoformat(x) for x in days}


def next_trading_day(d):
    """Audit B07: skips weekends AND NSE holidays (a holiday-shifted expiry used to be missed live)."""
    d += timedelta(days=1)
    while True:
        hol = nse_holidays(d.year)
        if hol is None:
            print(f"warning: no NSE holiday list for {d.year} in {HOLIDAYS_F.name} - weekends only", flush=True)
            hol = set()
        if d.weekday() < 5 and d not in hol:
            return d
        d += timedelta(days=1)


def symbol(inst, index, exp, strike, typ):
    r = inst[(inst["name"] == index) & (inst["expiry"] == exp) & (inst["strike"] == strike) &
             (inst["instrument_type"] == typ)]
    return None if r.empty else "NFO:" + r.iloc[0]["tradingsymbol"]


# ----------------------------------------------------------------------------- paper book + messages
def load_book():
    if not PAPER_F.exists():
        return []
    return json.loads(PAPER_F.read_text())        # audit B02: a corrupt book raises; never read as [] and overwritten


def save_book(b):
    PAPER_F.parent.mkdir(exist_ok=True)
    tmp = PAPER_F.with_suffix(".tmp")
    try:                                          # atomic: temp file + rename (audit B02)
        tmp.write_text(json.dumps(b, indent=1, default=str))
        os.replace(tmp, PAPER_F)
    finally:
        tmp.unlink(missing_ok=True)


def tell(text, chat=True):
    """Telegram (paired chat) if set up, always the log file."""
    LOG_F.parent.mkdir(exist_ok=True)
    with LOG_F.open("a") as f:
        f.write(f"\n**{now():%Y-%m-%d %H:%M}** {text}\n")
    try:
        from .tg import send
        if chat:
            send(text)
    except Exception as e:
        print("telegram failed:", type(e).__name__)
    print(text, flush=True)


# ----------------------------------------------------------------------------- strategy 1: expiry condor
def vix_median(k):
    end = now().date() - timedelta(days=1)
    v = k.candles(INDICES["INDIAVIX"], "day", end - timedelta(days=120), end)
    return float(v["close"].tail(60).median())


CONDOR_ON = False      # GOAL.md: avg win Rs 514 vs avg loss Rs 2,275, worst -Rs 11,837 -> fails low-risk/high-reward


def condor(k=None):
    if not CONDOR_ON:
        print("condor switched off - it fails the goal's risk/reward rules (GOAL.md)")
        return
    k = k or kite()
    today = now().date()
    inst = k.instruments()
    book = load_book()
    for ix in ("NIFTY", "BANKNIFTY"):
        exp = nearest_expiry(inst, ix, today)
        if exp != today or any(t["day"] == str(today) and t["strat"] == "condor" and t["index"] == ix for t in book):
            continue
        q = k.ltp([QUOTE_SYM[ix], QUOTE_SYM["INDIAVIX"]])
        S, vix = q[QUOTE_SYM[ix]], q[QUOTE_SYM["INDIAVIX"]]
        med = vix_median(k)
        if vix >= med:
            tell(chat=False, text=f"⏸ {ix} expiry today, but VIX {vix:.2f} >= its 60-day median {med:.2f} (not calm) - no condor.")
            continue
        step, lot = O.STEP[ix], O.LOT[ix]
        em = S * vix / 100 * O.IV_X[ix] * math.sqrt(1 / 252)
        kc, kp = math.ceil((S + CONDOR_M * em) / step) * step, math.floor((S - CONDOR_M * em) / step) * step
        legs = [(kc, "CE", -1), (kp, "PE", -1), (kc + CONDOR_W * step, "CE", 1), (kp - CONDOR_W * step, "PE", 1)]
        syms = [symbol(inst, ix, exp, float(s), t) for s, t, _ in legs]
        if None in syms:
            tell(chat=False, text=f"{ix}: a condor strike is not listed - skipped")
            continue
        px = k.ltp(syms)
        credit = sum(-side * px[s] for (_, _, side), s in zip(legs, syms))
        if credit < 2:
            tell(chat=False, text=f"{ix}: condor credit only {credit:.1f} pts - skipped")
            continue
        maxloss = (CONDOR_W * step - credit) * lot
        t = dict(day=str(today), strat="condor", index=ix, lots=1, lot=lot, legs=[
            dict(sym=s, strike=st, type=ty, side=sd, entry=paper_fill(px[s], sd), ltp=px[s])
            for (st, ty, sd), s in zip(legs, syms)],
            credit=sum(-sd * paper_fill(px[s], sd) for (_, _, sd), s in zip(legs, syms)), maxloss=maxloss, status="open", opened=str(now()))
        book.append(t)
        save_book(book)
        tell(f"🟢 <b>{ix} expiry condor</b> (calm day, VIX {vix:.2f} < {med:.2f})\n"
             f"SELL {kc:.0f} CE @ {px[syms[0]]:.1f} · SELL {kp:.0f} PE @ {px[syms[1]]:.1f}\n"
             f"BUY {kc + CONDOR_W * step:.0f} CE @ {px[syms[2]]:.1f} · BUY {kp - CONDOR_W * step:.0f} PE @ {px[syms[3]]:.1f}\n"
             f"Credit {credit:.1f} pts = ₹{credit * lot:,.0f}/lot · max loss ₹{maxloss:,.0f}/lot · hold to the close")


# ----------------------------------------------------------------------------- strategy 2: afternoon trend
def today_bars(k, ix):
    d = now().date()
    df = k.candles(INDICES[ix], "5minute", d, d)
    return df[df.index <= now() - timedelta(minutes=5)]


def trend(k=None, until=time(15, 15)):
    if not may_open():
        return
    while now().time() < time(13, 30):          # the rule is defined at 13:30 - wait if started early
        _time.sleep(20)
    k = k or kite()
    today = now().date()
    inst = k.instruments()
    book = load_book()
    active = {}
    for ix in ("NIFTY", "BANKNIFTY"):
        exp = nearest_expiry(inst, ix, today)
        if exp is None or exp not in (today, next_trading_day(today)):
            continue
        if any(t["day"] == str(today) and t["strat"] == "trend" and t["index"] == ix for t in book):
            continue
        b = today_bars(k, ix)
        b = b[b.index.time <= time(13, 25)]          # audit B06: the 13:30 rule's bars, same as trend_options.signal
        if len(b) < 40:
            continue
        o0, c = float(b["open"].iloc[0]), float(b["close"].iloc[-1])
        tp = (b["high"] + b["low"] + b["close"]) / 3
        vwap = float(tp.mean())
        mv = c / o0 - 1
        side = 1 if (mv >= TREND_MOVE and c > vwap) else -1 if (mv <= -TREND_MOVE and c < vwap) else 0
        if not side:
            old = (mv >= 0.009 and c > vwap) or (mv <= -0.009 and c < vwap)          # the pre-6-Dec 0.9% rule
            tell(chat=False, text=f"{ix} 13:30: move {mv * 100:+.2f}% / VWAP {vwap:,.0f} - no afternoon trend."
                 + (" (Would have traded under the old 0.9% rule - skipped, watch only.)" if old else ""))
            continue
        step, lot = O.STEP[ix], O.LOT[ix]
        typ = "CE" if side > 0 else "PE"
        strike = round(c / step) * step - side * step                       # 1 strike in the money
        sym = symbol(inst, ix, exp, float(strike), typ)
        if not sym:
            continue
        px = k.ltp([sym, QUOTE_SYM[ix]])
        stop = min(vwap, float(b["low"].tail(4).min())) if side > 0 else max(vwap, float(b["high"].tail(4).max()))
        n = lots_now()
        lot = lot * n
        cap = round(loss_caps()[0] * n, 2)
        from .atlas.live.smc_tag import live_tag              # label only (owner order 12 Dec): no rule change
        s15, al15, s15_line = live_tag(k, INDICES[ix], today, side)
        t = dict(day=str(today), strat="trend", index=ix, lots=n, lot=lot, sym=sym, side=side, entry=paper_fill(px[sym], 1), ltp=px[sym],
                 index_entry=px[QUOTE_SYM[ix]], index_stop=stop, status="open", opened=str(now()), cap=cap,
                 shadow=brake()[0], smc15=s15, smc15_aligned=al15)
        book.append(t)
        save_book(book)
        active[ix] = t
        tell(tag(t) + f"🚀 <b>{ix} afternoon trend {'UP' if side > 0 else 'DOWN'}</b> ({mv * 100:+.2f}% from open, "
             f"{'above' if side > 0 else 'below'} VWAP)\nBUY {sym[4:]} @ ₹{px[sym]:.1f} (₹{px[sym] * lot:,.0f}/lot)\n"
             f"Exit if {ix} {'falls below' if side > 0 else 'rises above'} {stop:,.0f}, or if the option falls to "
             f"₹{cap_price(px[sym], lot, cap):.1f} (paper loss cap ₹{cap:,.0f}), else at 15:15."
             + real_line(px[sym], O.LOT[ix])[0] + s15_line)
    while active and now().time() < until:
        _time.sleep(30)
        q = k.ltp([QUOTE_SYM[ix] for ix in active] + [t["sym"] for t in active.values()])
        for ix in list(active):
            t, lvl = active[ix], q[QUOTE_SYM[ix]]
            if paper_fill(q.get(t["sym"], 1e9), -1) <= cap_price(t["entry"], t["lot"], trade_cap(t)):
                exit_trend(k, t, f"loss cap ₹{trade_cap(t):,.0f}")
                active.pop(ix)
            elif (t["side"] > 0 and lvl < t["index_stop"]) or (t["side"] < 0 and lvl > t["index_stop"]):
                exit_trend(k, t, f"stop: {ix} {lvl:,.0f}")
                active.pop(ix)
    for t in active.values():
        exit_trend(k, t, "15:15 exit")


def exit_trend(k, t, why):
    px = paper_fill(k.ltp([t["sym"]])[t["sym"]], -1)
    book = load_book()
    for b in book:
        if b["day"] == t["day"] and b["strat"] == "trend" and b["index"] == t["index"] and b["status"] == "open":
            b.update(status="closed", exit=px, why=why, closed=str(now()))
            buy, sell = t["entry"] * t["lot"], px * t["lot"]
            b["pnl"] = round(sell - buy - O.charges(buy, sell, 2), 0)
            t = b
    save_book(book)
    tell(tag(t) + f"🔴 <b>SELL {t['sym'][4:]}</b> @ ₹{px:.1f} ({why}) · paper P&L ₹{t.get('pnl', 0):+,.0f}/lot")


# ----------------------------------------------------------------------------- strategy 3: 60-min demand reversal
DEMAND_VARIANT = "60m-any-2R-rr0-htfnone"
DEMAND_MAX_BARS = 35


def demand(k=None):
    """Hourly (10:16 .. 15:16): new NIFTY 60-min demand-zone reversal -> paper-buy 1-ITM CALL (expiry >= 5 trading
    days away); open trades: exit on the index stop / target (2R) or after 35 hourly candles."""
    from .demand import scan
    k = k or kite()
    today = now().date()
    h = k.candles(INDICES["NIFTY"], "60minute", today - timedelta(days=120), today)
    h = h[h.index + timedelta(minutes=60) <= now()]                  # completed candles only
    h = h[(h.index.time >= time(9, 15)) & (h.index.time <= time(15, 25))]
    book = load_book()
    lvl = k.ltp([QUOTE_SYM["NIFTY"]])[QUOTE_SYM["NIFTY"]]
    for t in [x for x in book if x["strat"] == "demand" and x["status"] == "open"]:
        bars_held = int((h.index > pd.Timestamp(t["bar"])).sum())
        cur = paper_fill(k.ltp([t["sym"]])[t["sym"]], -1)
        why = f"loss cap ₹{trade_cap(t):,.0f}" if cur <= cap_price(t["entry"], t["lot"], trade_cap(t)) else \
            "stop" if lvl <= t["index_stop"] else "target" if lvl >= t["index_target"] else \
            "35 hours" if bars_held >= DEMAND_MAX_BARS else None
        if why:
            px = cur
            buy, sell = t["entry"] * t["lot"], px * t["lot"]
            t.update(status="closed", exit=px, why=why, closed=str(now()),
                     pnl=round(sell - buy - O.charges(buy, sell, 2), 0))
            tell(tag(t) + f"🔴 <b>SELL {t['sym'][4:]}</b> @ ₹{px:.1f} ({why}, NIFTY {lvl:,.0f}) · paper P&L ₹{t['pnl']:+,.0f}/lot")
    save_book(book)
    if len(h) < 60:
        return
    sig = [x for x in scan("NIFTY", "60minute", df=h.copy(), up=np.ones(len(h), bool))
           if x["variant"] == DEMAND_VARIANT and x["t_in"] == h.index[-1]]
    if not sig or any(x["strat"] == "demand" and x.get("bar") == str(h.index[-1]) for x in book):
        return
    if not may_open():
        return
    vix_now, vix_med = k.ltp([QUOTE_SYM["INDIAVIX"]])[QUOTE_SYM["INDIAVIX"]], vix_median(k)
    if vix_now < vix_med:                       # filter (30 Nov): demand zones pay on nervous days (10/12 years better)
        tell(chat=False, text=f"demand-zone signal skipped: calm day (VIX {vix_now:.2f} < 60-day median {vix_med:.2f})")
        return
    s_ = sig[0]
    inst = k.instruments()
    exps = sorted(x for x in inst[inst["name"] == "NIFTY"]["expiry"].unique() if np.busday_count(today, x) >= 5)
    if not exps:
        return
    step, lot = O.STEP["NIFTY"], O.LOT["NIFTY"]
    strike = round(lvl / step) * step - step
    sym = symbol(inst, "NIFTY", exps[0], float(strike), "CE")
    if not sym:
        return
    px = k.ltp([sym])[sym]
    n = lots_now()
    lot = lot * n
    cap = round(loss_caps()[0] * n, 2)
    t = dict(day=str(today), strat="demand", cap=cap, index="NIFTY", lots=n, lot=lot, sym=sym, entry=paper_fill(px, 1), ltp=px, bar=str(h.index[-1]),
             index_entry=lvl, index_stop=s_["stop"], index_target=s_["target"], status="open", opened=str(now()),
             shadow=brake()[0])
    book.append(t)
    save_book(book)
    tell(tag(t) + f"🟩 <b>NIFTY demand-zone reversal (60-min)</b>: dropped into demand, reversed, retested, broke higher\n"
         f"BUY {sym[4:]} @ ₹{px:.1f} (₹{px * lot:,.0f}/lot)\nExit if NIFTY &lt; {s_['stop']:,.0f} (below the zone) "
         f"or &gt; {s_['target']:,.0f} (target 2R), or if the option falls to ₹{cap_price(px, lot, cap):.1f} "
         f"(paper loss cap ₹{cap:,.0f}), else after ~5 trading days. Multi-day trade."
         + real_line(px, O.LOT["NIFTY"])[0])


# ----------------------------------------------------------------------------- close + summary
def close(k=None):
    k = k or kite()
    today = str(now().date())
    for t in [t for t in load_book() if t["day"] == today and t["status"] == "open" and t["strat"] == "trend"]:
        exit_trend(k, t, "15:26 sweep: watch loop ended early")      # audit B01: never leave a trend trade open
    book = load_book()
    open_c =[t for t in book if t["day"] == today and t["status"] == "open" and t["strat"] == "condor"]
    if open_c:
        q = k.ltp([l["sym"] for t in open_c for l in t["legs"]])
        for t in open_c:
            px = {l["sym"]: paper_fill(q[l["sym"]], -l["side"]) for l in t["legs"]}   # close: sell wings, buy shorts
            back = sum(l["side"] * px[l["sym"]] for l in t["legs"])          # +wings, -shorts
            pts = t["credit"] + back
            buy = sum(l["entry"] for l in t["legs"] if l["side"] > 0) + sum(px[l["sym"]] for l in t["legs"] if l["side"] < 0)
            sell = sum(l["entry"] for l in t["legs"] if l["side"] < 0) + sum(px[l["sym"]] for l in t["legs"] if l["side"] > 0)
            t.update(status="closed", pnl=round(pts * t["lot"] - O.charges(buy * t["lot"], sell * t["lot"], 8), 0),
                     closed=str(now()))
    save_book(book)
    day = [t for t in book if t["day"] == today and t["status"] == "closed"]
    if day:
        tot = sum(t["pnl"] for t in day)
        allp = sum(t.get("pnl", 0) for t in book if t["status"] == "closed")
        tell(chat=False, text="📊 <b>Paper result today</b>: " + " · ".join(f"{t['index']} {t['strat']} ₹{t['pnl']:+,.0f}" for t in day)
             + f" = <b>₹{tot:+,.0f}</b>\nAll paper trades so far: ₹{allp:+,.0f} since start; fund now ₹{fund_now():,.0f} "
               f"({len([t for t in book if t['status'] == 'closed'])} trades)")


# ----------------------------------------------------------------------------- real option data capture
def history(k=None):
    """Download / extend SENSEX index history (day, 5-min, minute) with today's login -> data/SENSEX_*.parquet.
    The token is read from Kite's quote (not hard-coded) and the last close is checked against the live price."""
    from .download import DATA as DD, INTERVALS
    k = k or kite()
    today = now().date()
    # extend the NSE index library too (needed to check the option model against the captured real option candles)
    for name, tk in INDICES.items():
        for iv in ("day", "5minute", "minute"):
            f = DD / f"{name}_{iv}.parquet"
            if not f.exists():
                continue
            old = pd.read_parquet(f)
            start = old.index.max().date() + timedelta(days=1)
            if start <= today:
                new = k.candles(tk, iv, start, today)
                df = pd.concat([old, new]).sort_index()
                df[~df.index.duplicated(keep="last")].to_parquet(f)
                print(f"{name} {iv}: +{len(new)} candles -> {df.index.max()}", flush=True)
    tok = k.token(QUOTE_SYM["SENSEX"])
    for iv in ("day", "15minute", "5minute", "minute"):
        f = DD / f"SENSEX_{iv}.parquet"
        old = pd.read_parquet(f) if f.exists() else None
        start = (old.index.max().date() + timedelta(days=1)) if old is not None and len(old) else date(2015, 1, 1)
        new = k.candles(tok, iv, start, today) if start <= today else None
        df = pd.concat([x for x in (old, new) if x is not None and len(x)]).sort_index()
        df = df[~df.index.duplicated(keep="last")]
        df.to_parquet(f)
        print(f"SENSEX {iv}: {df.index.min()} -> {df.index.max()} ({len(df):,} candles)", flush=True)
    last, ltp = float(df.close.iloc[-1]), k.ltp([QUOTE_SYM["SENSEX"]])[QUOTE_SYM["SENSEX"]]
    print(f"check: last minute close {last:,.0f} vs live {ltp:,.0f}", flush=True)
    assert abs(last / ltp - 1) < 0.03, "SENSEX download does not match the live price - wrong token?"


def reader(k=None):
    """NIFTY market read (algo/nifty/reader.py) on today's completed 1-min candles -> results/nifty_now.md.
    Telegram only at the ~11:20 and ~13:20 runs (context, not a signal); the other runs only log."""
    from .nifty.context import from_ohlc
    from .nifty.reader import snapshot
    k = k or kite()
    t = now()
    today = t.date()
    x = k.candles(INDICES["NIFTY"], "minute", today, today)
    x = x[x.index <= t.replace(second=0, microsecond=0) - timedelta(minutes=1)]   # completed minutes only
    if x.empty:
        return
    dd = k.candles(INDICES["NIFTY"], "day", today - timedelta(days=150), today - timedelta(days=1))
    vx = k.candles(INDICES["INDIAVIX"], "day", today - timedelta(days=150), today)
    d = dd[["open", "high", "low", "close"]].copy()
    d.index = pd.to_datetime(d.index).normalize()
    d.loc[pd.Timestamp(today)] = [x.open.iloc[0], x.high.max(), x.low.min(), x.close.iloc[-1]]
    inst = k.instruments()
    exp = nearest_expiry(inst, "NIFTY", today)
    D = from_ohlc(d, "NIFTY", vx.close, expiry_today=(exp == today))
    text, info = snapshot(x, D.iloc[-1], dte_ok=exp in (today, next_trading_day(today)))
    (ROOT / "results" / "nifty_now.md").write_text(text.replace("<b>", "**").replace("</b>", "**") + "\n")
    hm = t.hour * 60 + t.minute
    tell(text, chat=(11 * 60 + 15 <= hm <= 11 * 60 + 50) or (13 * 60 + 15 <= hm <= 13 * 60 + 45))   # Actions runs can start late


def futprobe(k=None):
    """Can Kite give CONTINUOUS NIFTY futures candles (real volume + OI) for past years? -> results/futprobe.md"""
    k = k or kite()
    r = requests.get("https://api.kite.trade/instruments/NFO", headers=k.h, timeout=60)
    r.raise_for_status()
    f = pd.read_csv(io.StringIO(r.text))
    f = f[(f["name"] == "NIFTY") & (f["segment"] == "NFO-FUT")].sort_values("expiry")
    tok = int(f.instrument_token.iloc[0])
    L = [f"# Kite continuous NIFTY futures probe ({now():%Y-%m-%d %H:%M})", "", f"Front contract {f.tradingsymbol.iloc[0]} token {tok}", "",
         "| Interval | Window | Candles | Volume > 0 | OI > 0 | First | Last |", "|---|---|---|---|---|---|---|"]
    for iv, a, b in (("day", date(2015, 1, 1), date(2015, 12, 31)), ("minute", date(2016, 3, 1), date(2016, 3, 10)),
                     ("5minute", date(2019, 6, 3), date(2019, 6, 14)), ("minute", date(2025, 6, 2), date(2025, 6, 6))):
        try:
            c = k.candles(tok, iv, a, b, continuous=True, oi=True)
            L.append(f"| {iv} | {a} - {b} | {len(c)} | {(c.volume > 0).mean() * 100 if len(c) else 0:.0f}% | "
                     f"{(c.oi > 0).mean() * 100 if len(c) else 0:.0f}% | {c.index.min() if len(c) else '-'} | {c.index.max() if len(c) else '-'} |")
        except Exception as ex:
            L.append(f"| {iv} | {a} - {b} | ERROR {str(ex)[:120]} ||||")
    (ROOT / "results" / "futprobe.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


def capture(k=None, width=15):
    k = k or kite()
    d = now().date()
    inst = k.instruments()
    try:                                                   # SENSEX (BSE) - never let it break the NSE capture
        inst = pd.concat([inst, k.instruments("BFO")])
        ixs = ("NIFTY", "BANKNIFTY", "SENSEX")
    except Exception as ex:
        print("BFO instruments failed:", ex, flush=True)
        ixs = ("NIFTY", "BANKNIFTY")
    OPT_DIR.mkdir(parents=True, exist_ok=True)
    spots = k.ltp([QUOTE_SYM[ix] for ix in ixs])
    for ix in ixs:
        exps = sorted(x for x in inst[inst["name"] == ix]["expiry"].unique() if x >= d)[:2]
        S, step = spots[QUOTE_SYM[ix]], O.STEP[ix]
        atm = round(S / step) * step
        frames = []
        for e in exps:
            sel = inst[(inst["name"] == ix) & (inst["expiry"] == e) &
                       (inst["strike"].between(atm - width * step, atm + width * step))]
            for r in sel.itertuples():
                c = k.candles(int(r.instrument_token), "minute", d, d, oi=True)   # oi column: research data only
                if len(c):
                    c = c.assign(expiry=e, strike=r.strike, type=r.instrument_type)
                    frames.append(c)
        if frames:
            pd.concat(frames).to_parquet(OPT_DIR / f"{d}_{ix}.parquet")
            print(ix, "saved", sum(len(f) for f in frames), "option candles", flush=True)


if __name__ == "__main__":
    {"condor": condor, "trend": trend, "close": close, "capture": capture, "demand": demand,
     "history": history, "reader": reader, "futprobe": futprobe}[sys.argv[1]]()
