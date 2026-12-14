from datetime import date

import pandas as pd

from algo import kite


def test_extract_token_from_url_or_bare():
    assert kite.extract_token("https://127.0.0.1/?action=login&type=login&status=success&request_token=abc123") == "abc123"
    assert kite.extract_token("  abc123 \n") == "abc123"


def test_checksum_is_sha256_of_key_token_secret():
    import hashlib
    assert kite.checksum("k", "t", "s") == hashlib.sha256(b"kts").hexdigest()


def test_candles_are_fetched_in_chunks_and_deduplicated(monkeypatch):
    calls = []

    def fake_get(self, path, params):
        calls.append(params)
        return {"candles": [[params["from"][:10] + "T09:15:00+0530", 1, 2, 0.5, 1.5, 10],
                            [params["from"][:10] + "T09:15:00+0530", 1, 2, 0.5, 1.5, 10]]}

    monkeypatch.setattr(kite.Kite, "_get", fake_get)
    k = kite.Kite("tok", api_key="key")
    df = k.candles(256265, "minute", date(2024, 1, 1), date(2024, 6, 30))
    assert len(calls) == 4                      # 182 days in 60-day chunks
    assert df.index.is_unique and list(df.columns) == ["open", "high", "low", "close", "volume"]
    assert isinstance(df.index, pd.DatetimeIndex) and df.index.tz is None


def test_get_retries_transient_network_errors(monkeypatch):
    """Audit B01: a connection reset / timeout must be retried, not kill the live loop."""
    import requests

    seq = [requests.ConnectionError("reset by peer"), requests.Timeout("read timeout")]

    class R:
        status_code = 200

        def json(self):
            return {"data": {"ok": 1}}

    def fake(*a, **k):
        if seq:
            raise seq.pop(0)
        return R()

    monkeypatch.setattr(kite.requests, "get", fake)
    monkeypatch.setattr(kite.time, "sleep", lambda s: None)
    assert kite.Kite("tok", api_key="key")._get("/quote", {}) == {"ok": 1}


def test_get_gives_up_after_bounded_network_retries(monkeypatch):
    import pytest
    import requests

    n = []

    def fake(*a, **k):
        n.append(1)
        raise requests.ConnectionError("down")

    monkeypatch.setattr(kite.requests, "get", fake)
    monkeypatch.setattr(kite.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError, match="too many retries"):
        kite.Kite("tok", api_key="key")._get("/quote", {})
    assert len(n) == 6
