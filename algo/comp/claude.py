"""TRADER B - Claude's discretionary decisions. Claude (the model, at scheduled checkpoints in its Claude Code
session) reads the readable market summaries, forms its own view and records a structured decision here BEFORE the
outcome exists. This module does not decide anything: it validates, timestamps and appends.

Decision log results/comp/claude/decisions.jsonl - append-only, hash-chained (each line carries the SHA-256 of the
previous line), so an edited or deleted past decision is detected (verify). The engine fills a decision only on a
snapshot taken after its timestamp.

  python -m algo.comp.claude show                 market now + Claude's own book (never the ATLAS book or signals)
  python -m algo.comp.claude decide '<json>'      open | modify | close | cancel | skip | review | note
  python -m algo.comp.claude verify

open requires: symbol (from results/comp/market/chain_<IX>.csv), qty (lots x lot size), limit (max premium),
stop_px (premium stop), direction, thesis, observations, invalidation, wrong_if, exit_plan; optional targets
[{px, qty}], trail {after, gap}, idx_stop {level, dir}, idx_target {level, dir}, time_exit "HH:MM".
The planned loss at the limit (entry) and the stop, incl. both orders' charges, must be <= Rs 1,550 (5%).

Conditional (breakout) entry, rules 1.4: an open may carry trigger {"index": "NIFTY"|"SENSEX", "dir": "above"|"below",
"level": <index level>, "valid_until": "HH:MM"}. The engine keeps the order dormant and checks the index LTP on every
minute snapshot after the decision; the first snapshot where the index is above (below) the level arms it, and it then
fills like any other order (ask depth, <= limit, FILL_TRIES). Not triggered by valid_until (default the square-off
time) -> recorded as expired. cancel {id, reason} withdraws a not-yet-filled order.

Rules 1.5: modify {id, reason, + any of limit, stop_px, trigger, targets, idx_stop, idx_target, time_exit, trail}
applies to a pending (unfilled) order as well as to an open position, and is re-checked: pending -> planned loss at the
new limit/stop <= the cap; open -> a stop below the real entry must keep the loss from the entry <= the cap
(limit/trigger cannot change after the fill). A modify that breaks the cap is refused, never silently stored."""
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone

import pandas as pd

from . import config as C
from .engine import planned_loss

NEED_OPEN = ("symbol", "qty", "limit", "stop_px", "direction", "thesis", "observations", "invalidation", "wrong_if",
             "exit_plan")


def ist_now():
    return datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=5, minutes=30)


def lines(path=None):
    path = path or C.CLAUDE_LOG
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def h(rec):
    body = {k: v for k, v in rec.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def verify(path=None):
    prev = "genesis"
    for i, r in enumerate(lines(path)):
        if r.get("prev") != prev or r.get("hash") != h(r) or r.get("seq") != i:
            return False, i
        prev = r["hash"]
    return True, None


def chain():
    out = {}
    for f in C.MARKET.glob("chain_*.csv"):
        try:
            out.update({r.symbol: r for r in pd.read_csv(f).itertuples()})
        except (OSError, ValueError, AttributeError, pd.errors.ParserError, pd.errors.EmptyDataError) as e:
            print(f"comp.claude: skipped unreadable {f.name}: {type(e).__name__}: {e}", file=sys.stderr)
    return out


def log_path(trader="CLAUDE"):
    return C.CLAUDE_LOG if trader == "CLAUDE" else C.OUT / C.DISCRETIONARY[trader][0] / "decisions.jsonl"


def _book(trader):
    """The trader's own book.json; None only when it does not exist yet. A corrupt book RAISES (audit A1): treating
    it as 'full cash, no positions' could let the trader overspend or open a second position."""
    f = C.OUT / C.DISCRETIONARY[trader][0] / "book.json"
    try:
        txt = f.read_text()
    except FileNotFoundError:
        return None
    try:
        b = json.loads(txt)
        float(b["cash"]), list(b["open"])
        return b
    except (ValueError, KeyError, TypeError) as e:
        raise ValueError(f"corrupt competition book {f}: {type(e).__name__}: {e}") from e


def free_cash(trader="CLAUDE"):
    b = _book(trader)
    return C.CAPITAL if b is None else float(b["cash"])


def open_positions(trader="CLAUDE"):
    """{id: position} from the trader's own book.json (filled, still open)."""
    b = _book(trader)
    return {} if b is None else {x["id"]: x for x in b["open"]}


def _check_trigger(tr, symbol):
    if not isinstance(tr, dict) or tr.get("dir") not in ("above", "below") or tr.get("index") not in C.UNDERLYINGS:
        return "trigger needs index (NIFTY/SENSEX), dir (above/below) and level"
    try:
        tr["level"] = float(tr["level"])
    except Exception:
        return "trigger level must be a number"
    if not str(symbol).split(":")[1].startswith(tr["index"]):
        return "trigger index must be the option's own index"
    tr["valid_until"] = tr.get("valid_until") or C.FLAT_BY
    if tr["valid_until"] > C.FLAT_BY:
        return f"trigger valid_until after {C.FLAT_BY}"
    return None


GATED = ("open", "modify", "close", "cancel", "skip")   # CLI only: Claude's trade decisions pass algo.comp.trader_b
MODIFIABLE = ("limit", "stop_px", "trigger", "targets", "idx_stop", "idx_target", "time_exit", "trail")


def _validate_modify(d, trader, path, opened):
    """Rules 1.5: a modify is re-checked like an open. Pending (unfilled) order: the new limit/stop must keep the planned
    loss <= the cap. Open position: a stop below the actual entry must keep (entry - stop) loss <= the cap."""
    base = None
    for r in lines(path):
        if r.get("id") != d["id"]:
            continue
        if r["action"] == "open":
            base = dict(r)
        elif r["action"] == "modify" and base is not None:
            base.update({k: r[k] for k in MODIFIABLE if k in r})
    if base is None:
        return "no open decision with this id"
    if not any(k in d for k in MODIFIABLE):
        return f"modify needs one of {MODIFIABLE}"
    new = dict(base, **{k: d[k] for k in MODIFIABLE if k in d})
    exch, qty = new["symbol"][:3], int(new["qty"])
    if d.get("time_exit") and d["time_exit"] > C.FLAT_BY:
        return f"time_exit after {C.FLAT_BY}"
    pos = opened.get(d["id"])
    if pos is not None:                                       # filled: risk from the real entry
        if "limit" in d or "trigger" in d:
            return "limit/trigger cannot change after the fill"
        entry = float(pos["entry_px"])
        stop = float(new["stop_px"])
        if stop < entry:
            pl = planned_loss(entry, stop, int(pos["qty"]), exch)
            if pl > C.MAX_LOSS_TRADE:
                return f"planned loss {pl:,.0f} > {C.MAX_LOSS_TRADE:,.0f} from the entry {entry}"
            d["planned_loss_from_entry"] = round(pl, 2)
        return None
    if "trigger" in d:                                        # pending: re-check like an open
        err = _check_trigger(d["trigger"], new["symbol"])
        if err:
            return err
    if not 0 < float(new["stop_px"]) < float(new["limit"]):
        return "stop_px must be below the limit"
    pl = planned_loss(float(new["limit"]), float(new["stop_px"]), qty, exch)
    if pl > C.MAX_LOSS_TRADE:
        return f"planned loss {pl:,.0f} > {C.MAX_LOSS_TRADE:,.0f}"
    d["planned_loss_at_limit"] = round(pl, 2)
    return None


def validate(d, ch=None, cash=None, trader="CLAUDE", path=None, opened=None):
    ch = chain() if ch is None else ch
    a = d.get("action")
    if a not in ("open", "modify", "close", "cancel", "skip", "review", "note"):
        return f"unknown action {a}"
    if a == "open":
        miss = [k for k in NEED_OPEN if d.get(k) in (None, "", [])]
        if miss:
            return f"missing {miss}"
        r = ch.get(d["symbol"])
        if r is None:
            return "symbol not in the latest NIFTY/SENSEX chain"
        if not str(d["symbol"]).startswith(("NFO:NIFTY", "BFO:SENSEX")) or str(d["symbol"]).startswith("NFO:NIFTYNXT"):
            return "only NIFTY and SENSEX options are allowed"
        if int(d["qty"]) % int(r.lot):
            return f"qty must be a multiple of the lot {int(r.lot)}"
        if not 0 < float(d["stop_px"]) < float(d["limit"]):
            return "stop_px must be below the limit"
        exch = d["symbol"][:3]
        pl = planned_loss(float(d["limit"]), float(d["stop_px"]), int(d["qty"]), exch)
        if pl > C.MAX_LOSS_TRADE:
            return f"planned loss {pl:,.0f} > {C.MAX_LOSS_TRADE:,.0f}"
        need = float(d["limit"]) * int(d["qty"]) * 1.001 + 25
        cash = free_cash(trader) if cash is None else cash
        if need > cash:
            return f"needs ~{need:,.0f}, free cash {cash:,.0f}"
        if d.get("time_exit") and d["time_exit"] > C.FLAT_BY:
            return f"time_exit after {C.FLAT_BY}"
        tr = d.get("trigger")
        if tr is not None:
            err = _check_trigger(tr, d["symbol"])
            if err:
                return err
        d["planned_loss_at_limit"] = round(pl, 2)
    if a in ("modify", "close", "cancel", "review") and not d.get("id"):
        return "id required"
    if a in ("modify", "close", "cancel", "skip") and not d.get("reason"):
        return "reason required"
    if a == "modify":
        return _validate_modify(d, trader, path or log_path(trader), open_positions(trader) if opened is None else opened)
    return None


def decide(d, path=None, now=None, trader="CLAUDE"):
    path = path or log_path(trader)
    err = validate(d, trader=trader, path=path)
    if err:
        raise ValueError(err)
    ok, bad = verify(path)
    if not ok:
        raise RuntimeError(f"decision log tampered at line {bad} - refusing to append")
    old = lines(path)
    t = now or ist_now()
    if d["action"] == "open" and not d.get("id"):
        n = sum(1 for x in old if x["action"] == "open" and x["t"][:10] == f"{t:%Y-%m-%d}") + 1
        d["id"] = f"{C.DISCRETIONARY[trader][1]}-{t:%Y%m%d}-{n:02d}"
    rec = dict(seq=len(old), t=f"{t:%Y-%m-%d %H:%M:%S}", rules_version=C.RULES_VERSION,
               market_snapshot=_snap_ref(), **d, prev=old[-1]["hash"] if old else "genesis")
    rec["hash"] = h(rec)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")
    return rec


def _snap_ref():
    """Which market snapshot the decision was made on (time + SHA-256 of the summary files)."""
    out = {}
    try:
        out["now_snapshot_ist"] = json.loads((C.MARKET / "now.json").read_text()).get("snapshot_ist")
    except FileNotFoundError:
        pass
    except (ValueError, AttributeError) as e:
        out["now_snapshot_ist"] = None
        print(f"comp.claude: unreadable now.json: {type(e).__name__}: {e}", file=sys.stderr)
    hs = hashlib.sha256()
    for f in sorted(C.MARKET.glob("*.csv")) + [C.MARKET / "now.json"]:
        if f.exists():
            hs.update(f.read_bytes())
    out["summary_sha256"] = hs.hexdigest()[:16]
    return out


def orders(start, path=None, trader="CLAUDE"):
    out = []
    for r in lines(path or log_path(trader)):
        if r["t"][:10] < str(start) or r["action"] not in ("open", "modify", "close", "cancel"):
            continue
        o = dict(r, trader=trader)
        for k in ("limit", "stop_px"):
            if k in o:
                o[k] = float(o[k])
        out.append(o)
    return out


def show():
    try:
        now = json.loads((C.MARKET / "now.json").read_text())
    except Exception:
        now = {}
    print(json.dumps(now, indent=1))
    try:
        print((C.OUT / "claude" / "book.md").read_text())
    except Exception:
        print("no Claude book yet")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "show"
    if cmd == "show":
        show()
    elif cmd == "verify":
        print(verify())
    elif cmd == "decide":
        d = json.loads(sys.argv[2])
        if d.get("action") in GATED:
            sys.exit("Trader B gate (owner, 11 Dec): open/modify/close/cancel/skip go through "
                     "python -m algo.comp.trader_b decide <file> (prompt: algo/comp/trader_b_prompt.md)")
        print(json.dumps(decide(d), indent=1))


if __name__ == "__main__":
    main()
