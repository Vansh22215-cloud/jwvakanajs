"""Trader B spec-exit watcher (owner, 16 Dec 2026: spec exits; ~14:50 "fix the time stop for fill delay").

One pass, for Claude's open position only (paper competition; no real orders, read-only market data):
  1. time stop: 6 min after the FILL (book.json "opened") without the peak premium reaching +8% -> EXIT now;
  2. otherwise the spec trail: ADJUST the stop up to spec_trail_max when it is >= 1 rupee above the current stop.
Every action goes through algo.comp.trader_b draft/decide (the gate stays the authority) and is journalled.
Run from the repo root, e.g. every ~45 s:  PYTHONPATH=. python tools/spec_watch.py
Exit codes: 0 = done/nothing to do, 3 = flat.
"""
import json
import sys

import algo.comp.claude as claude
import algo.comp.trader_b as T

JOURNAL = "results/comp/claude/journal.md"


def exit_sent(pid):
    """An EXIT (engine 'close') is already decided for this id: wait for the engine, do not send another."""
    return any(r.get("id") == pid and r.get("action") == "close" for r in claude.lines())


def journal(now, obj, text):
    with open(JOURNAL, "a") as f:
        f.write(f"- {now:%H:%M} IST {json.dumps(obj)} {text}\n")


def main():
    now = T.ist_now()
    b = json.load(open("results/comp/claude/book.json"))
    o = b.get("open") or []
    if not o:
        print("flat", (b.get("metrics") or {}).get("realised"))
        return 3
    p = o[0]
    pid, e, st = p["id"], float(p["entry_px"]), float(p["stop_px"])
    if exit_sent(pid):
        print(f"{now:%H:%M:%S} EXIT already sent for {pid}; waiting for the engine")
        return 0
    snap = T.save_snapshot(T.build_snapshot(now))
    ix = "SENSEX" if p["symbol"].startswith("BFO") else "NIFTY"
    con = next((c for c in snap["indices"][ix]["contracts"] if c["symbol"] == p["symbol"]), None)
    bid = (con or {}).get("bid") or 0
    best = max(float(p.get("best_bid") or 0), bid)
    top = T.spec_trail_max(e, best)
    print(f"{snap['market_snapshot_ist'][11:]} bid {bid} best {best} ({(best / e - 1) * 100:+.1f}%) "
          f"stop {st} allowed {top} opened {p.get('opened')}")
    if T.spec_mode(now) and T.spec_time_stop(p.get("opened"), now, e, best):
        rat = (f"Spec time stop: filled {e} at {str(p.get('opened'))[11:]} and {T.SPEC_TIME_STOP_MIN} minutes after the "
               f"fill the peak premium is {best} ({(best / e - 1) * 100:+.1f}%), short of +8%, so the move has not "
               f"come. Tape now: {snap['indices'][ix]['tape_state'][:80]}.")
        d = T.draft(dict(snapshot_id=snap["snapshot_id"], action="EXIT", rationale=rat), now)
        ok, rec = T.decide(d, now)
        print("EXIT", "ok" if ok else rec.get("errors"))
        if ok:
            journal(now, dict(action="EXIT", snapshot_id=snap["snapshot_id"], id=pid), rat)
        return 0
    if snap["book"]["unconfirmed_modifies"]:
        print("waiting for the engine to confirm the last modify")
        return 0
    if top is None or top < st + 1:
        return 0
    new = T.tick_down(top)
    rat = (f"Spec trail: peak premium {best} is {(best / e - 1) * 100:+.1f}% on the {e} fill, so the stop moves from "
           f"{st} to {new} per the owner's 16 Dec exit rules. Tape: {snap['indices'][ix]['tape_state'][:60]}.")
    d = T.draft(dict(snapshot_id=snap["snapshot_id"], action="ADJUST", stop=new, rationale=rat), now)
    ok, rec = T.decide(d, now)
    print("ADJUST", new, "ok" if ok else rec.get("errors"))
    if ok:
        journal(now, dict(action="ADJUST", snapshot_id=snap["snapshot_id"], id=pid, stop=new), rat)
    return 0


if __name__ == "__main__":
    sys.exit(main())
