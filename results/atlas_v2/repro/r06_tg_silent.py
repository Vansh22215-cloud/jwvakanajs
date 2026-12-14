"""R06 tg.send() returns True although Telegram refused both attempts (e.g. 429 Too Many Requests); no retry, no log."""
import os
import algo.tg as T
os.environ["TELEGRAM_BOT_TOKEN"] = "x"
T.chat_id = lambda: "1"
calls = []
class R:
    def json(self): return {"ok": False, "error_code": 429, "description": "Too Many Requests: retry after 5"}
T.requests.post = lambda *a, **k: (calls.append(1), R())[1]
print("send() ->", T.send("🚀 NIFTY afternoon trend UP ..."), "| Telegram calls:", len(calls), "| every one refused")
