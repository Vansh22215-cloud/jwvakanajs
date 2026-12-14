"""Audit B09: an unknown F&O ban list must not read as 'nothing banned'."""
import algo.fnostocks as F


class R:
    def __init__(self, code, text):
        self.status_code, self.text = code, text


def test_blocked_page_is_unknown(monkeypatch):
    monkeypatch.setattr(F.requests, "get", lambda *a, **k: R(403, "<html><body>Access Denied</body></html>"))
    assert F.ban_list() is None


def test_network_error_is_unknown(monkeypatch):
    def boom(*a, **k):
        raise ConnectionError("x")
    monkeypatch.setattr(F.requests, "get", boom)
    assert F.ban_list() is None


def test_real_csv_parsed(monkeypatch):
    monkeypatch.setattr(F.requests, "get", lambda *a, **k: R(200, "Securities in Ban For the Trade Date 14-DEC-2026:\n1,RBLBANK\n2,  sail \n"))
    assert F.ban_list() == {"RBLBANK", "SAIL"}


def test_empty_ban_day_is_empty_set(monkeypatch):
    monkeypatch.setattr(F.requests, "get", lambda *a, **k: R(200, "Securities in Ban For the Trade Date 14-DEC-2026: NIL\n"))
    assert F.ban_list() == set()
