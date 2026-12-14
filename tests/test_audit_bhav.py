"""Audit phase 4 scaffold: algo/bhav.py (both NSE formats, empty, HTTP failures). No network."""
import io
import zipfile
from datetime import date

import pandas as pd
import pytest
import requests

from algo import bhav as B

UDIFF = ("TckrSymb,FinInstrmTp,XpryDt,StrkPric,OptnTp,OpnPric,HghPric,LwPric,ClsPric,SttlmPric,TtlTradgVol\n"
         "NIFTY,IDO,2026-12-15,26000,CE,100,120,90,110,110,5000\n"
         "NIFTY,IDO,2026-12-29,26000,CE,200,220,190,210,210,10\n"      # > 7 days out: dropped
         "RELIANCE,STO,2026-12-29,1500,CE,1,1,1,1,1,1\n"               # stock option: dropped
         "FINNIFTY,IDO,2026-12-15,24000,PE,5,6,4,5,5,7\n")             # not NIFTY/BANKNIFTY: dropped
OLD = ("INSTRUMENT,SYMBOL,EXPIRY_DT,STRIKE_PR,OPTION_TYP,OPEN,HIGH,LOW,CLOSE,SETTLE_PR,CONTRACTS\n"
       "OPTIDX,BANKNIFTY,04-Jan-2024,47000,PE,300,320,280,310,310,900\n"
       "FUTIDX,NIFTY,25-Jan-2024,0,XX,1,1,1,1,1,1\n")


def test_happy_udiff_format():
    df = B.parse(UDIFF.encode(), date(2026, 12, 14))
    assert len(df) == 1
    r = df.iloc[0]
    assert (r.symbol, r.expiry, r.strike, r.type, r.close, r.day) == ("NIFTY", date(2026, 12, 15), 26000.0, "CE", 110,
                                                                      date(2026, 12, 14))


def test_happy_old_format_and_url_switch():
    df = B.parse(OLD.encode(), date(2024, 1, 1))
    assert df[["symbol", "strike", "type"]].values.tolist() == [["BANKNIFTY", 47000.0, "PE"]]
    assert "fo01JAN2024bhav" in B.url(date(2024, 1, 1))
    assert "BhavCopy_NSE_FO_0_0_0_20240708" in B.url(date(2024, 7, 8))


def test_edge_header_only_file_gives_empty_frame():
    df = B.parse(UDIFF.splitlines()[0].encode() + b"\n", date(2026, 12, 14))
    assert df.empty and "close" in df.columns


def _zip(text):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("x.csv", text)
    return buf.getvalue()


class R:
    def __init__(self, code, content=b""):
        self.status_code, self.content = code, content

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


def test_failure_404_is_holiday_none_and_errors_give_none(monkeypatch, tmp_path):
    monkeypatch.setattr(B, "DATA", tmp_path)
    monkeypatch.setattr(B.time, "sleep", lambda s: None)
    monkeypatch.setattr(B.requests, "get", lambda *a, **k: R(404))
    assert B.get(date(2026, 12, 25)) is None
    calls = []
    monkeypatch.setattr(B.requests, "get", lambda *a, **k: (calls.append(1), R(503))[1])
    assert B.get(date(2026, 12, 24)) is None and len(calls) == 3        # bounded retries
    assert not list(tmp_path.glob("*.parquet"))                         # nothing cached on failure


def test_get_caches_a_good_day(monkeypatch, tmp_path):
    monkeypatch.setattr(B, "DATA", tmp_path)
    monkeypatch.setattr(B.time, "sleep", lambda s: None)
    monkeypatch.setattr(B.requests, "get", lambda *a, **k: R(200, _zip(UDIFF)))
    d = date(2026, 12, 14)
    assert len(B.get(d)) == 1
    monkeypatch.setattr(B.requests, "get", lambda *a, **k: pytest.fail("must read the cache"))
    assert len(B.get(d)) == 1
