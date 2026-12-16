"""BAR-CLOSE STOCK SCAN LOOP (owner order 12 Dec: "Do it. Want it instantly on the spot.").

Runs the SAME stock scan as `python -m algo.fnostocks live` (gap & go + S3, unchanged rules, same dedup file
results/stock_alerts.json, same freshness labels and MIS block), but instead of one scan every ~15 minutes it scans
right after EVERY 5-minute bar close from 10:15 to 12:30 IST (LAG seconds after the close, so Kite has the bar).
The 45-day history is fetched once; each later scan fetches only today's candles (Kite's ~3 requests/s limit still
means ~75 s for ~218 stocks, so an alert lands ~1.5-2 min after its bar closes instead of a median ~7 min).
At the hourly :20 bar it also runs the NIFTY demand scan + reader that the 10:21-12:21 'demandstocks' run did,
because this loop holds the live.yml queue meanwhile. Alert state is committed and pushed after every scan.

  python -m algo.stocksloop          (live.yml task=stocksloop)
No real orders are ever placed."""
import os
import subprocess
import sys
import time as _time
from datetime import datetime, time, timedelta

START, END = time(10, 15), time(12, 30)      # bar-close boundaries scanned (approved window)
LAG = 20                                     # seconds after the bar close
DEMAND_AT = (time(10, 20), time(11, 20), time(12, 20))


def slots(day, start=START, end=END):
    """Every 5-minute bar-close boundary start..end on `day`, plus LAG seconds."""
    t, out = datetime.combine(day, start), []
    while t.time() <= end:
        out.append(t + timedelta(seconds=LAG))
        t += timedelta(minutes=5)
    return out


def next_slot(now, day=None):
    """The first slot still ahead of `now` (None when the window is over)."""
    for s in slots(day or now.date()):
        if s >= now:
            return s
    return None


def save(msg):
    """Commit + push results so a runner loss never loses alert state (only on Actions)."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True, timeout=120)
    sh('git config user.name "algo-bot"; git config user.email "algo-bot@users.noreply.github.com"; git add results')
    if sh("git diff --cached --quiet").returncode != 0:      # public results (before stage 3); none after it
        sh(f'git commit -qm "{msg}"')
        for i in range(5):
            if sh("git pull --rebase -X theirs -q && git push -q").returncode == 0:
                break
            sh("git rebase --abort")
            _time.sleep(3 + 3 * i)
        else:
            print("push failed (the final Save results step retries)", flush=True)
    r = sh(f'bash tools/core.sh save "{msg}"')               # stage 3: results live in the private core
    if r.stdout.strip():
        print(r.stdout.strip()[-300:], flush=True)


def run(sleep=_time.sleep, clock=None, scan=None, extra=None):
    from .live import now
    from . import fnostocks as F
    clock = clock or now
    cache = {}
    scan = scan or (lambda: F.live(cache=cache))
    extra = extra or (lambda: [subprocess.run([sys.executable, "-m", "algo.live", x], timeout=300)
                               for x in ("demand", "reader")])
    done = 0
    t0 = clock()
    if t0.time() < START:                  # warm the history cache before the first bar close
        try:
            scan()
        except Exception as e:
            print("warm-up scan failed:", str(e)[:120], flush=True)
    while True:
        s = next_slot(clock())
        if s is None:
            break
        wait = (s - clock()).total_seconds()
        if wait > 0:
            sleep(wait)
        a = clock()
        try:
            scan()
        except Exception as e:
            print(f"{a:%H:%M:%S} scan failed:", str(e)[:120], flush=True)
        done += 1
        print(f"slot {s:%H:%M:%S} scan {a:%H:%M:%S} -> {clock():%H:%M:%S}", flush=True)
        if (s - timedelta(seconds=LAG)).time() in DEMAND_AT:
            try:
                extra()
            except Exception as e:
                print("demand/reader failed:", str(e)[:120], flush=True)
        save(f"live: stocksloop {s:%Y-%m-%d %H:%M}")
    print(f"loop over: {done} bar-close scans", flush=True)
    return done


if __name__ == "__main__":
    run()
