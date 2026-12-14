from algo import tg


def fake_api(store, ups):
    def api(method, files=None, **d):
        if method == "getUpdates":
            if "offset" in d:
                ups.clear()
            return {"ok": True, "result": list(ups)}
        if method in ("getMe", "getWebhookInfo"):
            return {"ok": True, "result": {"username": "test_bot"}}
        store.append((method, d))
        return {"ok": True}
    return api


def test_pair_then_login_only_from_owner_chat(tmp_path, monkeypatch):
    monkeypatch.setenv("KITE_API_SECRET", "s3cret")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.setattr(tg, "CHAT_F", tmp_path / "chat.enc")
    monkeypatch.setattr(tg, "TOKEN_F", tmp_path / "token.enc")
    sent, ups = [], [{"update_id": 1, "message": {"text": "/start", "chat": {"id": 42, "type": "private"}}}]
    monkeypatch.setattr(tg, "api", fake_api(sent, ups))
    tg.pair()
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    assert tg.chat_id() == "42" and sent[-1][1]["chat_id"] == "42"
    import algo.kite as K
    monkeypatch.setattr(K, "login", lambda rt: "ACCESS-" + rt)
    ups += [{"update_id": 2, "message": {"text": "https://127.0.0.1/?request_token=EVIL&action=login", "chat": {"id": 7}}}]
    assert tg.try_login() is False and not (tmp_path / "token.enc").exists()      # stranger ignored
    ups += [{"update_id": 3, "message": {"text": "https://127.0.0.1/?action=login&status=success&request_token=GOOD",
                                         "chat": {"id": 42}}}]
    assert tg.try_login() is True
    assert tg._crypt(enc_file=tmp_path / "token.enc", decrypt=True) == "ACCESS-GOOD"
    assert all(m[1]["chat_id"] == "42" for m in sent)


def test_listen_survives_a_network_error(monkeypatch):
    import requests
    from algo import tg
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) == 1:
            raise requests.exceptions.ConnectionError("reset")
        return True
    monkeypatch.setattr(tg, "try_login", flaky)
    monkeypatch.setattr(tg.time, "sleep", lambda s: None)
    assert tg.listen(minutes=1) is True and len(calls) == 2


def test_send_retries_refusals_and_reports_failure(monkeypatch, capsys):
    """Audit B03: a refused alert (429 / 5xx / network error) is retried; a lost one returns False and is logged."""
    import requests
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setattr(tg, "chat_id", lambda: "1")
    monkeypatch.setattr(tg.time, "sleep", lambda s: None)
    seq = [requests.ConnectionError("reset"), {"ok": False, "error_code": 429, "parameters": {"retry_after": 1}},
           {"ok": True}]
    calls = []

    def api(method, files=None, **d):
        calls.append(d)
        x = seq.pop(0)
        if isinstance(x, Exception):
            raise x
        return x

    monkeypatch.setattr(tg, "api", api)
    assert tg.send("🚀 trend UP") is True and len(calls) == 3 and "parse_mode" in calls[-1]

    monkeypatch.setattr(tg, "api", lambda method, files=None, **d: {"ok": False, "error_code": 502,
                                                                     "description": "Bad Gateway"})
    assert tg.send("🔴 SELL") is False
    assert "telegram send FAILED" in capsys.readouterr().out
