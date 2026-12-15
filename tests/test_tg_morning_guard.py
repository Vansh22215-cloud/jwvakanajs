"""The morning-link guard in .github/workflows/telegram.yml.

Bug (15 Dec 2026, also mistakes_log #28): GitHub fired the previous day's morning timers at 00:28 and 01:27 IST.
Those runs correctly sent nothing (outside 07:45-11:00), but the guard then counted them as "a telegram run
already happened today", so every real 08:07/08:37/09:07 timer would also have sent nothing.
Only an earlier run created inside the 07:45-11:00 IST window may block a later link.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

WF = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "telegram.yml"


def guard_code(run_id, day):
    text = WF.read_text()
    m = re.search(r'python3 -c "(import sys, json.*?)"\)', text, re.S)
    assert m, "guard snippet not found in telegram.yml"
    code = "\n".join(line.strip() if i else line for i, line in enumerate(m.group(1).splitlines()))
    return code.replace("${{ github.run_id }}", str(run_id)).replace("$DAY", day)


def earlier(runs, run_id=100, day="2026-12-15"):
    out = subprocess.run([sys.executable, "-c", guard_code(run_id, day)], input=json.dumps({"workflow_runs": runs}),
                         capture_output=True, text=True, check=True)
    return int(out.stdout.strip())


def run(i, utc):
    return {"id": i, "created_at": utc}


def test_late_midnight_fires_do_not_block_the_morning_link():
    # 00:28 and 01:27 IST on 15 Dec (18:58 / 19:57 UTC on 14 Dec)
    assert earlier([run(1, "2026-12-14T18:58:41Z"), run(2, "2026-12-14T19:57:46Z")]) == 0


def test_an_earlier_run_inside_the_window_still_blocks_a_second_link():
    # 08:31 IST dispatch on 15 Dec
    assert earlier([run(3, "2026-12-15T03:01:51Z")]) == 1


def test_other_days_and_later_runs_are_ignored():
    assert earlier([run(4, "2026-12-14T03:01:51Z"),      # yesterday 08:31 IST
                    run(200, "2026-12-15T02:50:00Z"),    # a later run id
                    run(5, "2026-12-15T06:00:00Z")]) == 0  # 11:30 IST, after the window
