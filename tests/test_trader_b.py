"""Trader B gate (algo/comp/trader_b.py) - SYNTHETIC market files only."""
import json
from datetime import datetime

import pandas as pd
import pytest

from algo.comp import claude, feed
from algo.comp import config as C
from algo.comp import trader_b as T

DAY = "2026-12-14"                      # a Monday
SYM = "NFO:NIFTY26D1526150CE"
NOW = datetime(2026, 12, 14, 10, 16, 30)
LATER = datetime(2026, 12, 14, 10, 17, 0)
RAT = "Tape bias up with 5m higher highs and higher lows. Close above prev_high 26000 one candle ago. Put writers adding."


def _m1(base, step, dip=0.0):
    t = pd.date_range(f"{DAY} 09:15", periods=60, freq="1min")
    c = [base + i * step - (dip if 40 <= i <= 44 else 0) for i in range(60)]   # 09:55 candle = a swing low
    return pd.DataFrame(dict(open=[x - 1 for x in c], high=[x + 2 for x in c], low=[x - 2 for x in c], close=c,
                             volume=0), index=pd.Index(t, name="time"))


def _chain(ix):
    rows = []
    if ix == "NIFTY":
        walls = {26300: 20e6, 26200: 15e6, 25950: 12e6, 25900: 11e6, 26250: 10e6}
        for k in range(25700, 26301, 50):
            for typ in ("CE", "PE"):
                px = max(5.0, 150 + ((26000 - k) if typ == "CE" else (k - 26000)) * 0.5)
                oi = walls.get(k, 1e6) if typ == "CE" else 3e6
                chg = (-1e6 if k == 25950 else 0.0) if typ == "CE" else 2e6
                rows.append(dict(symbol=f"NFO:NIFTY26D15{k}{typ}", expiry="2026-12-15", strike=float(k), type=typ,
                                 moneyness=(k - 26000) / 50, bid=px - 0.5, bid_qty=650, ask=px, ask_qty=650, spread=0.5,
                                 last_price=px, volume=65 * 1000.0, oi=oi, oi_chg_day=chg, iv=0.12, lot=65.0,
                                 exch_ts=f"{DAY} 10:16:01"))
    else:
        for k in range(83900, 84501, 100):
            for typ in ("CE", "PE"):
                px = max(5.0, 400 + ((84200 - k) if typ == "CE" else (k - 84200)) * 0.5)
                rows.append(dict(symbol=f"BFO:SENSEX26D17{k}{typ}", expiry="2026-12-17", strike=float(k), type=typ,
                                 moneyness=(k - 84200) / 100, bid=px - 1, bid_qty=100, ask=px, ask_qty=100, spread=1,
                                 last_price=px, volume=20 * 1000.0, oi=2e5, oi_chg_day=0.0, iv=0.13, lot=20.0,
                                 exch_ts=f"{DAY} 10:16:01"))
    return pd.DataFrame(rows)


@pytest.fixture
def mkt(tmp_path, monkeypatch):
    out = tmp_path / "out"
    m = out / "market"
    m.mkdir(parents=True)
    (out / "claude").mkdir()
    monkeypatch.setattr(C, "OUT", out)
    monkeypatch.setattr(C, "MARKET", m)
    monkeypatch.setattr(C, "CLAUDE_LOG", out / "claude" / "decisions.jsonl")
    monkeypatch.setattr(T, "SNAPS", out / "claude" / "snapshots")
    monkeypatch.setattr(T, "REJECTS", out / "claude" / "rejections.jsonl")
    (m / "now.json").write_text(json.dumps({
        "snapshot_ist": f"{DAY} 10:16:02",
        "NIFTY": dict(ltp=26012.0, day_open=25940.0, day_high=26014.0, day_low=25936.0, prev_close=25900.0,
                      expiries=["2026-12-15", "2026-12-22"], lot=65.0, atm=26000.0),
        "SENSEX": dict(ltp=84180.0, day_open=84000.0, day_high=84190.0, day_low=83990.0, prev_close=84050.0,
                       expiries=["2026-12-17", "2026-12-24"], lot=20.0, atm=84200.0)}))
    n, s = _m1(25940.0, 1.2, dip=8.0), _m1(84000.0, 3.0)
    n["index"], s["index"] = "NIFTY", "SENSEX"
    pd.concat([n, s]).to_csv(m / f"idx_1m_{DAY}.csv")
    days = pd.date_range("2026-12-07", "2026-12-11", freq="D")
    dh = pd.concat([pd.DataFrame(dict(open=25850.0, high=26000.0, low=25800.0, close=25900.0, volume=0, index="NIFTY"),
                                 index=pd.Index(days, name="time")),
                    pd.DataFrame(dict(open=84000.0, high=84400.0, low=83800.0, close=84050.0, volume=0, index="SENSEX"),
                                 index=pd.Index(days, name="time"))])
    dh.to_csv(m / "idx_day_hist.csv")
    _chain("NIFTY").to_csv(m / "chain_NIFTY.csv", index=False)
    _chain("SENSEX").to_csv(m / "chain_SENSEX.csv", index=False)
    q = [dict(minute=f"{DAY} 10:{i:02d}" if i >= 10 else f"{DAY} 10:0{i}", symbol=SYM, bid=148.5 + 3 * (i % 2),
              ask=149.0 + 3 * (i % 2), last_price=149.0) for i in range(0, 17)]
    q += [dict(minute=f"{DAY} 09:{i}", symbol=SYM, bid=148.5 + 3 * (i % 2), ask=149.0 + 3 * (i % 2), last_price=149.0)
          for i in range(57, 60)]
    q += [dict(r, symbol="NFO:NIFTY26D1526050CE") for r in q]
    pd.DataFrame(q).to_csv(m / "opt_1m_recent.csv", index=False)
    return out


def snap(now=NOW):
    f = C.MARKET / "now.json"
    j = json.loads(f.read_text())
    j["snapshot_ist"] = f"{now:%Y-%m-%d %H:%M}:02"
    f.write_text(json.dumps(j))
    return T.save_snapshot(T.build_snapshot(now))


def enter(s, now=LATER, **kw):
    a = dict(snapshot_id=s["snapshot_id"], action="ENTER", instrument="NIFTY", expiry="2026-12-15", strike=26150,
             side="CE", lots=1, breakout_level_key="prev_high", stop_level_key="swing_low_0955",
             target_level_key="call_wall_26200", rationale=RAT)
    a.update(kw)
    return T.draft(a, now)


def test_snapshot_is_computed_from_files(mkt):
    s = snap()
    I = s["indices"]["NIFTY"]
    assert I["tape_bias"] == "up" and I["trend_5m"] == "up" and I["oi"]["writers"] == "puts adding more"
    assert I["levels"]["prev_high"] == 26000.0 and I["candles_5m"][-1][0] == "10:10"
    con = next(c for c in I["contracts"] if c["symbol"] == SYM)
    assert con["atr_1m"] == 3.0 and con["spread_pct"] < 1 and 0.15 < con["delta"] < 0.3
    assert "no VWAP" in I["tape_state"] and set(s["indices"]) == {"NIFTY", "SENSEX"}


def test_clean_entry_is_recorded_with_computed_stop_and_trail(mkt):
    s = snap()
    d = enter(s)
    # chart stop: 09:55 swing low 25,978 - buffer 3 = 25,975 (37 pts); premium backstop 75 - 1.15 x delta x 37
    assert d["stop"] == 65.45 and d["t1"] == 117.05 and all(d["checklist"].values())
    ok, rec = T.decide(d, LATER)
    assert ok, rec
    assert rec["action"] == "open" and rec["stop_px"] == 65.45 and rec["time_exit"] == "15:15"
    assert rec["idx_stop"] == {"level": 25975.0, "dir": "below"}
    assert rec["trail"] == {"after": 117.05, "gap": 22.5} and rec["targets"] == []
    assert rec["trader_b"]["snapshot_id"] == s["snapshot_id"] and claude.verify()[0]


def test_chosen_stop_is_rejected_then_cooldown_blocks_rephrasing(mkt):
    s = snap()
    d = enter(s)
    d["stop"] = 70.0                                   # a stop typed by hand, not from the chart level
    ok, rec = T.decide(d, LATER)
    assert not ok and any(e.startswith("K1") for e in rec["errors"])
    ok2, rec2 = T.decide(enter(s), LATER)
    assert not ok2 and any(e.startswith("C9") for e in rec2["errors"])
    assert claude.verify(T.REJECTS)[0] and not claude.lines()


def test_altered_snapshot_value_is_rejected(mkt):
    s = snap()
    d = enter(s)
    d["context_snapshot"]["indices"]["NIFTY"]["spot"] = 26020.0
    ok, rec = T.decide(d, LATER)
    assert not ok and any(e.startswith("D1") for e in rec["errors"])


def test_stale_snapshot_blocks_entry(mkt):
    s = snap()
    late = datetime(2026, 12, 14, 10, 22, 0)
    ok, rec = T.decide(enter(s, now=late), late)
    assert not ok and any(e.startswith("D2") for e in rec["errors"])


def test_arguing_with_the_tape_is_rejected(mkt):
    s = snap()
    d = enter(s, strike=26000, side="PE", stop_level_key="swing_high_0950", target_level_key="prev_low")
    d["checklist"] = {str(i): True for i in range(1, 8)}
    ok, rec = T.decide(d, LATER)
    assert not ok and any(e.startswith("T2") for e in rec["errors"])


def test_pnl_in_reasoning_is_rejected(mkt):
    s = snap()
    d = enter(s, rationale="Breakout above prev_high with puts adding. Need to recover today's loss.")
    d["checklist"] = {str(i): True for i in range(1, 8)}
    ok, rec = T.decide(d, LATER)
    assert not ok and any(e.startswith("T3") for e in rec["errors"])


def test_wall_closer_than_t1_and_override_once_a_day(mkt):
    s = snap()
    d = enter(s, target_level_key="call_wall_26250")    # 238 pts, beyond the 26,200 wall 188 pts away
    assert d["checklist"]["3"] is False
    d["checklist"]["3"] = True
    ok, rec = T.decide(d, LATER)
    assert not ok and any(e.startswith("E2") for e in rec["errors"])
    s2 = snap(datetime(2026, 12, 14, 10, 27, 30))
    t = datetime(2026, 12, 14, 10, 28, 0)
    d = enter(s2, now=t, target_level_key="call_wall_26250", override=dict(check_id="E2", reason="26,200 writers covering",
                                                       expected_cost="~₹840 at the stop"))
    d["checklist"]["3"] = True
    ok, rec = T.decide(d, t)
    assert ok, rec.get("errors")
    assert T.book_state(t)["overrides_used"] == 1
    errs, _ = T.evaluate(dict(d, override=dict(check_id="E1", reason="r", expected_cost="c")), t)
    assert any(e[0] == "V2" for e in errs)


def test_late_breakout_rejected(mkt, monkeypatch):
    s = snap()
    d = enter(s, breakout_level_key="round_below")      # 26,000 round_below? no: crossing 25,950 is many candles ago
    d["checklist"] = {str(i): True for i in range(1, 8)}
    lv = s["indices"]["NIFTY"]["levels"]
    since, _ = T.breakout(s["indices"]["NIFTY"]["candles_5m"], lv["day_open"], True)
    d["breakout_level_key"] = "day_open"
    ok, rec = T.decide(d, LATER)
    assert since > 2 and not ok and any(e.startswith("E1") for e in rec["errors"])


def test_friday_cutoff_and_no_trade_format(mkt):
    fri = datetime(2026, 12, 18, 13, 40)
    errs = T._check_enter(dict(instrument="NIFTY", side="CE", expiry="2026-12-22", tape_state="", rationale="x",
                               strike=26000, lots=1, entry_limit=150, t1=180, t2=0, stop=138, trail_rule="",
                               checklist={}, override=None), snap(), T.book_state(fri), fri, True, {"data_age_s": 0})
    assert any(e[0] == "S1" for e in errs)
    s = snap()
    d = T.draft(dict(snapshot_id=s["snapshot_id"], action="NO_TRADE", rationale="Nothing to do."), LATER)
    ok, rec = T.decide(d, LATER)
    assert not ok and any(e.startswith("F3") for e in rec["errors"])
    d = T.draft(dict(snapshot_id=s["snapshot_id"], action="NO_TRADE",
                     rationale="Item 2 fails: no completed close beyond a level on SENSEX or NIFTY."), LATER)
    ok, rec = T.decide(d, LATER)
    assert ok and rec["action"] == "skip"


def test_flip_rule_after_a_stop_out(mkt):
    pd.DataFrame([dict(id="C-20261214-01", symbol=SYM, index="NIFTY", type="CE", opened=f"{DAY} 09:40:02",
                       closed=f"{DAY} 10:05:02", exit_reason="premium stop", net=-800.0)]).to_csv(
        C.OUT / "ledger_CLAUDE.csv", index=False)
    s = snap()
    d = T.draft(dict(snapshot_id=s["snapshot_id"], action="NO_TRADE", rationale="Item 2 fails: no fresh break."), LATER)
    ok, rec = T.decide(d, LATER)
    assert not ok and any(e.startswith("R1") for e in rec["errors"])
    d["flip_assessment"] = "PE side: tape bias up, puts adding - no PE."
    ok, rec = T.decide(d, LATER)
    assert ok
    st = T.book_state(LATER)
    assert st["flip_assessed"] and SYM in st["stopped_symbols"]


def test_adjust_before_half_t1_refused(mkt):
    s = snap()
    ok, rec = T.decide(enter(s), LATER)
    assert ok
    (C.OUT / "claude" / "book.json").write_text(json.dumps(dict(cash=20000, open=[dict(
        id=rec["id"], symbol=SYM, qty=65, entry_px=75.05, stop_px=65.45, best_bid=80.0, opened=f"{DAY} 10:17:02")])))
    pd.DataFrame([dict(id=rec["id"], opened=f"{DAY} 10:17:02", closed=None, exit_reason=None, net=None,
                       symbol=SYM, index="NIFTY", type="CE")]).iloc[0:0].to_csv(C.OUT / "ledger_CLAUDE.csv", index=False)
    t = datetime(2026, 12, 14, 10, 31, 0)
    s2 = snap(datetime(2026, 12, 14, 10, 30, 40))
    a = dict(snapshot_id=s2["snapshot_id"], action="ADJUST", stop=75.0, rationale="Move to breakeven on the 5m higher low.",
             override=dict(check_id="A1", reason="higher low", expected_cost="none"))
    ok, rej = T.decide(T.draft(a, t), t)
    assert not ok and any(e.startswith("A4") for e in rej["errors"])
    h = T.draft(dict(snapshot_id=s2["snapshot_id"], action="HOLD", rationale="Holding: bias up, stop 65.45 and T1 117.05."), t)
    ok, rec = T.decide(h, t)
    assert ok and rec["action"] == "note"


def test_claude_cli_gate_refuses_trade_actions(monkeypatch):
    monkeypatch.setattr("sys.argv", ["x", "decide", json.dumps(dict(action="open", symbol=SYM))])
    with pytest.raises(SystemExit) as e:
        claude.main()
    assert "trader_b" in str(e.value)


def test_feed_keeps_20_minutes_of_option_quotes(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "MARKET", tmp_path)
    t0 = pd.Timestamp(f"{DAY} 10:30:02")
    rows = [dict(kind="OPT", t_req=t0 - pd.Timedelta(minutes=m), minute=(t0 - pd.Timedelta(minutes=m)).floor("min"),
                 symbol=SYM, moneyness=0.0, bid=100.0, ask=101.0, last_price=100.5) for m in range(0, 30)]
    rows += [dict(kind="OPT", t_req=t0, minute=t0.floor("min"), symbol="FAR", moneyness=9.0, bid=1, ask=2, last_price=1),
             dict(kind="IDX", t_req=t0, minute=t0.floor("min"), symbol="NSE:NIFTY 50")]
    keep = feed.keep_recent(rows, t0)
    assert len(keep) == 21 and {r["symbol"] for r in keep} == {SYM}
    feed.write_opt_recent(keep)
    df = pd.read_csv(tmp_path / "opt_1m_recent.csv")
    assert list(df.columns) == ["minute", "symbol", "bid", "ask", "last_price"] and len(df) == 21


def test_noise_stop_and_no_room_are_rejected(mkt):
    s = snap()
    d = enter(s, stop_level_key="prev_high")            # 26,000 - 3 = 15 index pts under spot: inside the noise
    ok, rec = T.decide(d, LATER)
    assert not ok and any(e.startswith("K2") for e in rec["errors"])
    s2 = snap(datetime(2026, 12, 14, 10, 27, 30))
    t = datetime(2026, 12, 14, 10, 28, 0)
    d = enter(s2, now=t, stop_level_key="or_high", target_level_key="round_above")  # 88 pts of room, 56-pt stop
    ok, rec = T.decide(d, t)
    assert not ok and any(e.startswith("K5") for e in rec["errors"])


def test_stop_key_must_be_a_chart_level(mkt):
    s = snap()
    d = enter(s, stop_level_key="my_guess")
    d["checklist"] = {str(i): True for i in range(1, 8)}
    ok, rec = T.decide(d, LATER)
    assert not ok and any(e.startswith("K1") and "stop_level_key" in e for e in rec["errors"])


def test_owner_caps_1700_and_1260(mkt):
    # owner, 15 Dec 2026: "Yes, raise it to 1700 for both" (Claude's gate and the competition engine cap for both)
    assert T.RISK_CAP == 1700.0 and T.DAY_LOCKOUT == 1260.0 and C.MAX_LOSS_TRADE == 1700.0
    s = snap()
    d = enter(s, strike=26050)                          # delta ~0.4: ~₹1,100 at the chart stop, inside ₹1,700
    d["checklist"] = {str(i): True for i in range(1, 8)}
    errs, _ = T.check(d, LATER)
    assert not any(e[0] == "C8" for e in errs)
    d2 = enter(s, strike=26050, lots=2)                 # ~₹2,200 > ₹1,700
    errs2, _ = T.check(d2, LATER)
    assert any(e[0] == "C8" for e in errs2)


def test_rules_version_names_the_1700_cap():
    # config.py: changing a constant is a versioned rule change; 1.7 (15 Dec) raised MAX_LOSS_TRADE to 1,700
    # but RULES_VERSION still said 1.6, so every record since was stamped with the old version.
    assert C.MAX_LOSS_TRADE == 1700.0 and C.RULES_VERSION.startswith("1.7")


def test_swing_levels_are_breakout_levels(mkt):
    # owner, 16 Dec 2026: "Yes, add swing levels as breakout levels" - a CE may break a 5-min swing high,
    # a PE a 5-min swing low; the usual close-beyond / still-holding / <=2 candles checks apply.
    s = snap()
    I = s["indices"]["NIFTY"]
    hi = sorted(k for k in I["swings"] if k.startswith("swing_high_"))
    lo = sorted(k for k in I["swings"] if k.startswith("swing_low_"))
    assert hi and lo
    assert T.breakout_level(I, hi[-1], "CE") == I["swings"][hi[-1]]
    assert T.breakout_level(I, lo[-1], "PE") == I["swings"][lo[-1]]
    assert T.breakout_level(I, lo[-1], "CE") is None and T.breakout_level(I, hi[-1], "PE") is None
    assert T.breakout_level(I, "prev_high", "CE") == I["levels"]["prev_high"]
    d = enter(s, breakout_level_key=hi[-1])
    errs, comp = T.check(dict(d, checklist={str(i): True for i in range(1, 8)}), LATER)
    ids = {e[0] for e in errs}
    assert comp["breakout_level"] == I["swings"][hi[-1]] and comp["candles_since_break"] <= 2 and not ids
    late = T.breakout(I["candles_5m"], I["swings"][hi[-1]], True)[0]
    assert late == comp["candles_since_break"]           # same close-beyond / age rule as the other levels
    errs, _ = T.check(dict(enter(s, breakout_level_key=lo[-1]), checklist={str(i): True for i in range(1, 8)}), LATER)
    assert any(e[0] == "E0" and "swing_high" in e[1] for e in errs)   # wrong-side swing for a CE


def test_spec_mode_owner_16_dec(mkt, monkeypatch):
    # owner, 16 Dec 2026 (Claude only): fund ₹20,000, "have all freedom", trade the pasted spec today.
    s = snap()
    old = {e[0] for e in T.check(dict(enter(s, lots=3), checklist={str(i): True for i in range(1, 8)}), LATER)[0]}
    wall = {e[0] for e in T.check(dict(enter(s, target_level_key="call_wall_26250"),
                                       checklist={str(i): True for i in range(1, 8)}), LATER)[0]}
    assert "C6" in old and "E2" in wall and T.day_lockout(LATER) == 1260.0
    monkeypatch.setattr(T, "SPEC_FROM", DAY)
    new = {e[0] for e in T.check(dict(enter(s, lots=3), checklist={str(i): True for i in range(1, 8)}), LATER)[0]}
    wall = {e[0] for e in T.check(dict(enter(s, target_level_key="call_wall_26250"),
                                       checklist={str(i): True for i in range(1, 8)}), LATER)[0]}
    assert "C6" not in new and "C8" in new             # premium up to ₹20,000; the ₹1,700 risk cap still binds
    assert "E2" not in wall and "E4" not in wall       # walls are advisory
    assert T.day_lockout(LATER) == 2500.0 and T.SPEC_MAX_FILLED == 6
    assert T.spec_trail_max(100, 111) is None and abs(T.spec_trail_max(100, 112) - 102) < 1e-9
    assert abs(T.spec_trail_max(100, 120) - 110.4) < 1e-9 and abs(T.spec_trail_max(100, 140) - 133) < 1e-9
    assert abs(T.spec_trail_max(100, 200) - 194) < 1e-9


def test_spec_mode_adjust_breakeven_and_trail(mkt, monkeypatch):
    monkeypatch.setattr(T, "SPEC_FROM", DAY)
    s = snap()
    ok, rec = T.decide(enter(s), LATER)
    assert ok

    def book(best):
        (C.OUT / "claude" / "book.json").write_text(json.dumps(dict(cash=20000, open=[dict(
            id=rec["id"], symbol=SYM, qty=65, entry_px=75.05, stop_px=65.45, best_bid=best, opened=f"{DAY} 10:17:02")])))
    pd.DataFrame([dict(id=rec["id"], opened=f"{DAY} 10:17:02", closed=None, exit_reason=None, net=None,
                       symbol=SYM, index="NIFTY", type="CE")]).iloc[0:0].to_csv(C.OUT / "ledger_CLAUDE.csv", index=False)
    t = datetime(2026, 12, 14, 10, 31, 0)
    s2 = snap(datetime(2026, 12, 14, 10, 30, 40))
    adj = lambda st: T.evaluate(T.draft(dict(snapshot_id=s2["snapshot_id"], action="ADJUST", stop=st,
                                             rationale="Lock the gain per the spec trail."), t), t)[0]
    book(80.0)                                          # +6.6%: too early
    assert any(e[0] == "A4" for e in adj(76.55))
    book(86.0)                                          # +14.6%: breakeven +2% allowed, no override needed
    assert not adj(76.55)
    assert any(e[0] == "A4" for e in adj(80.0))         # tighter than the spec allows


def test_spec_time_stop_counts_from_the_fill_not_the_decision():
    # Owner 16 Dec: "fix the time stop for fill delay". C-20261216-03 was decided 14:18:43, filled 14:19:02,
    # best bid 261.2 on 266.5; the time stop was only applied by hand at 14:27 (8 min after the fill).
    opened, e = "2026-12-16 14:19:02", 266.5
    t = lambda hms: datetime(2026, 12, 16, *map(int, hms.split(":")))
    assert not T.spec_time_stop(opened, t("14:24:30"), e, 261.2)     # 5.5 min after the fill: still waiting
    assert T.spec_time_stop(opened, t("14:25:02"), e, 261.2)         # 6 min after the FILL: exit now
    assert not T.spec_time_stop(opened, t("14:30:00"), e, e * 1.08)  # reached +8%: the trail rules take over
    assert not T.spec_time_stop(None, t("14:30:00"), e, 261.2)       # not filled: no clock yet
    # a slow fill cannot eat the window: decided 14:18, filled 14:24 -> not due until 14:30
    assert not T.spec_time_stop("2026-12-16 14:24:00", t("14:29:00"), e, e)
    assert T.spec_time_stop("2026-12-16 14:24:00", t("14:30:00"), e, e)
