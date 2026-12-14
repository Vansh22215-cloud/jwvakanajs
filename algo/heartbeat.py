"""End-of-run line for every live.yml task (audit A3): silence must mean 'did not run', never 'died quietly'.

  python -m algo.heartbeat TASK OUTCOME LOGFILE [RUN_URL]
OUTCOME is the workflow step outcome (success / failure / cancelled). LOGFILE is the task's captured output: lines
with '::error::' or the word 'failed' mark the run DEGRADED (sub-steps that fail with `|| echo ...` keep the step
green). OK runs get one log line (results/paper_log.md, no Telegram); FAILED / DEGRADED runs also go to Telegram."""
import re
import sys
from pathlib import Path

BAD = re.compile(r"::error::|\bfailed\b", re.I)


def status(outcome, lines):
    bad = [x.strip() for x in lines if BAD.search(x)]
    if outcome != "success":
        return "FAILED", bad
    return ("DEGRADED", bad) if bad else ("OK", bad)


def message(task, st, bad, url=""):
    if st == "OK":
        return f"heartbeat: {task} finished OK"
    head = "⚠️ <b>live task FAILED</b>" if st == "FAILED" else "⚠️ <b>live task finished with errors</b>"
    body = "\n".join(f"• {b[:120]}" for b in bad[:5]) or "• (no error line captured - see the run log)"
    return (f"{head}: <b>{task}</b>\nAlerts or paper records from this run may be missing.\n{body}"
            + (f"\n{url}" if url else ""))


def main(argv):
    task, outcome, logf = argv[0], argv[1], Path(argv[2])
    url = argv[3] if len(argv) > 3 else ""
    try:
        lines = logf.read_text(errors="replace").splitlines()
    except OSError:
        lines = ["::error:: no task log captured"]
    st, bad = status(outcome, lines)
    from .live import tell
    tell(message(task, st, bad, url), chat=st != "OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
