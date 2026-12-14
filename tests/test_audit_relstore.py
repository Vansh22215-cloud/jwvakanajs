"""Audit phase 4 scaffold: tools/relstore.py (encrypted Release assets). gh is mocked: no network, no uploads."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import relstore as RS  # noqa: E402


class FakeGh:
    def __init__(self):
        self.assets, self.blobs, self.calls = [], {}, []

    def __call__(self, *args, data=None):
        a = list(args)
        self.calls.append(a)
        url = a[-1]
        if url.endswith("/releases/tags/atlas-data"):
            return json.dumps({"id": 7}).encode()
        if a[:2] == ["-X", "DELETE"]:
            aid = int(url.rsplit("/", 1)[1])
            self.assets = [x for x in self.assets if x["id"] != aid]
            return b""
        if "uploads.github.com" in url:
            name = url.split("name=")[1]
            path = a[a.index("--input") + 1]
            aid = 100 + len(self.blobs)
            self.blobs[aid] = open(path, "rb").read()
            self.assets.append(dict(id=aid, name=name, size=1, updated_at="t"))
            return b"{}"
        if "/releases/7/assets?" in url:
            return json.dumps(self.assets).encode()
        if "/releases/assets/" in url:
            return self.blobs[int(url.rsplit("/", 1)[1])]
        raise AssertionError(a)


@pytest.fixture
def gh(monkeypatch):
    f = FakeGh()
    monkeypatch.setattr(RS, "_api", f)
    return f


def test_happy_put_get_round_trip_is_encrypted(gh, monkeypatch, tmp_path):
    monkeypatch.setenv("CRYPT_KEY", "k" * 20)
    src = tmp_path / "a.parquet"
    src.write_bytes(b"secret option history")
    RS.put(str(src), "a.enc")
    assert b"secret option history" not in list(gh.blobs.values())[0]           # uploaded bytes are ciphertext
    out = tmp_path / "b"
    assert RS.get("a.enc", str(out)) and out.read_bytes() == b"secret option history"


def test_edge_put_replaces_same_name_and_get_absent_is_false(gh, monkeypatch, tmp_path):
    monkeypatch.setenv("CRYPT_KEY", "k" * 20)
    src = tmp_path / "a"
    src.write_bytes(b"1")
    RS.put(str(src), "x")
    RS.put(str(src), "x")
    assert [a["name"] for a in gh.assets] == ["x"]
    assert RS.get("nope", str(tmp_path / "c")) is False


def test_failure_no_key_refuses_to_upload(gh, monkeypatch, tmp_path):
    monkeypatch.delenv("CRYPT_KEY", raising=False)
    src = tmp_path / "a"
    src.write_bytes(b"plain")
    with pytest.raises(SystemExit, match="refusing"):
        RS.put(str(src), "x")
    assert not any("uploads.github.com" in c[-1] for c in gh.calls)


def test_failure_gh_error_raises_runtime_error(monkeypatch):
    class P:
        returncode, stdout, stderr = 1, b"", b"HTTP 404"
    monkeypatch.setattr(RS.subprocess, "run", lambda *a, **k: P())
    with pytest.raises(RuntimeError, match="404"):
        RS._api("repos/x")
