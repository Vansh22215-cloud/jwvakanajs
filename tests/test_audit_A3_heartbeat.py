"""Audit A3: every live.yml run ends with a heartbeat; failed or degraded runs reach Telegram."""
import algo.heartbeat as H
import algo.live as L


def run(tmp_path, monkeypatch, outcome, text):
    sent = []
    monkeypatch.setattr(L, "tell", lambda msg, chat=True: sent.append((msg, chat)))
    f = tmp_path / "task.log"
    f.write_text(text)
    H.main(["stockslive", outcome, str(f), "https://example/run/1"])
    return sent


def test_ok_run_logs_without_telegram(tmp_path, monkeypatch):
    s = run(tmp_path, monkeypatch, "success", "10:20 218 stocks, 0 book trade(s) today\n")
    assert s == [("heartbeat: stockslive finished OK", False)]


def test_swallowed_substep_failure_is_degraded(tmp_path, monkeypatch):
    s = run(tmp_path, monkeypatch, "success", "ok\nstock book failed\n")
    assert s[0][1] is True and "finished with errors" in s[0][0] and "stock book failed" in s[0][0]


def test_failed_step_reaches_telegram_with_link(tmp_path, monkeypatch):
    s = run(tmp_path, monkeypatch, "failure", "Traceback ...\n::error::stock scan failed or timed out (15 min)\n")
    assert s[0][1] is True and "FAILED" in s[0][0] and "https://example/run/1" in s[0][0]


def test_missing_log_counts_as_failure(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(L, "tell", lambda msg, chat=True: sent.append((msg, chat)))
    H.main(["closecap", "success", str(tmp_path / "nope.log")])
    assert sent[0][1] is True
