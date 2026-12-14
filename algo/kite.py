"""Kite Connect, read-only: login (request_token -> access_token) and historical candles.
Never places orders. Keys come only from environment variables (GitHub Secrets)."""
import hashlib
import os
import time
from datetime import date, datetime, timedelta

import pandas as pd
import requests

API = "https://api.kite.trade"
# Kite's longest range per request for each interval
MAX_DAYS = {"minute": 60, "3minute": 100, "5minute": 100, "10minute": 100, "15minute": 200,
            "30minute": 200, "60minute": 400, "day": 2000}
INDICES = {"NIFTY": 256265, "BANKNIFTY": 260105, "INDIAVIX": 264969}


def checksum(api_key, request_token, api_secret):
    return hashlib.sha256(f"{api_key}{request_token}{api_secret}".encode()).hexdigest()


def login(request_token, api_key=None, api_secret=None):
    """Exchange the one-time request_token (from the Kite login redirect) for today's access token."""
    api_key = api_key or os.environ["KITE_API_KEY"].strip()
    api_secret = api_secret or os.environ["KITE_API_SECRET"].strip()
    r = requests.post(f"{API}/session/token", timeout=30, headers={"X-Kite-Version": "3"},
                      data={"api_key": api_key, "request_token": request_token.strip(),
                            "checksum": checksum(api_key, request_token.strip(), api_secret)})
    if r.status_code != 200:
        raise RuntimeError(f"Kite login refused ({r.status_code}): {r.json().get('message', '')[:200]}")
    return r.json()["data"]["access_token"]


def extract_token(text):
    """Accept either the bare request_token or the whole redirect URL the owner copied."""
    text = text.strip()
    if "request_token=" in text:
        text = text.split("request_token=", 1)[1].split("&", 1)[0]
    return text


class Kite:
    def __init__(self, access_token, api_key=None, rate=3.0):
        self.key = api_key or os.environ["KITE_API_KEY"].strip()
        self.h = {"X-Kite-Version": "3", "Authorization": f"token {self.key}:{access_token}"}
        self.gap, self.last = 1.0 / rate, 0.0

    def _get(self, path, params):
        for attempt in range(6):
            wait = self.gap - (time.time() - self.last)
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
            try:
                r = requests.get(f"{API}{path}", headers=self.h, params=params, timeout=60)
            except (requests.ConnectionError, requests.Timeout):   # transient: retry (audit B01)
                time.sleep(2 * (attempt + 1))
                continue
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(2 * (attempt + 1))
                continue
            if r.status_code != 200:
                raise RuntimeError(f"Kite {path} {r.status_code}: {r.text[:200]}")
            return r.json()["data"]
        raise RuntimeError(f"Kite {path}: too many retries")

    def candles(self, token, interval, start, end, continuous=False, oi=False):
        """All candles start..end (dates), fetched in Kite-sized chunks. -> DataFrame indexed by IST time."""
        step = timedelta(days=MAX_DAYS[interval] - 1)
        rows, a = [], start
        while a <= end:
            b = min(a + step, end)
            d = self._get(f"/instruments/historical/{token}/{interval}",
                          {"from": f"{a} 09:00:00", "to": f"{b} 15:35:00", "oi": int(oi),
                           **({"continuous": 1} if continuous else {})})
            rows += d.get("candles", [])
            a = b + timedelta(days=1)
        if not rows:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume"] + (["oi"] if oi else []))
        df = pd.DataFrame(rows).iloc[:, :7 if oi else 6]
        df.columns = ["time", "open", "high", "low", "close", "volume"] + (["oi"] if oi else [])
        df["time"] = pd.to_datetime(df["time"]).dt.tz_localize(None)
        return df.drop_duplicates("time").set_index("time").sort_index()
