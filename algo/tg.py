"""Telegram: the owner's chat for the daily Kite login, instant paper-trade alerts and the end-of-day dashboard.

Setup (once): BotFather -> /newbot -> token into the GitHub secret TELEGRAM_BOT_TOKEN -> send /start to the bot ->
run the telegram workflow with task 'pair'. The chat id is then kept encrypted (with KITE_API_SECRET) in
config/tg_chat.enc; only that chat is ever read or written to.

  python -m algo.tg pair       remember the chat that sent /start
  python -m algo.tg morning    send today's Kite login link, then wait ~8 min for the pasted link
  python -m algo.tg poll       look once for a pasted login link (exits fast)
  python -m algo.tg test       send a test message
After a successful login the encrypted token is written to .kite/token.enc (the workflow caches it for the day)."""
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
CHAT_F = ROOT / "config" / "tg_chat.enc"
TOKEN_F = ROOT / ".kite" / "token.enc"
IST = timezone(timedelta(hours=5, minutes=30))


def _bot():
    return os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()


def api(method, files=None, **data):
    tok = _bot()
    if not tok:
        return None
    r = requests.post(f"https://api.telegram.org/bot{tok}/{method}", data=data, files=files, timeout=60)
    try:
        return r.json()
    except Exception:
        return None


def _crypt(text=None, enc_file=None, decrypt=False):
    pw = os.environ.get("KITE_API_SECRET", "").strip()
    if not pw:
        return None
    args = ["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-pass", "env:KITE_API_SECRET"]
    if decrypt:
        r = subprocess.run(args + ["-d", "-in", str(enc_file)], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else None
    enc_file.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(args + ["-salt", "-out", str(enc_file)], input=text, text=True, check=True)
    return True


def chat_id():
    c = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if c:
        return c
    return _crypt(enc_file=CHAT_F, decrypt=True) if CHAT_F.exists() else None


def _post(d, tries=3):
    """sendMessage with retry on 429 / 5xx / network errors (audit B03). A 4xx such as bad markup is not retried."""
    r = None
    for i in range(tries):
        try:
            r = api("sendMessage", **d) or {}
        except requests.RequestException as e:
            r = {"ok": False, "description": str(e)[:120]}
        code = r.get("error_code")
        if r.get("ok") or (code and code != 429 and code < 500):
            return r
        if i < tries - 1:
            time.sleep(min(float((r.get("parameters") or {}).get("retry_after") or 2 * (i + 1)), 30))
    return r


def send(text, html=True):
    c = chat_id()
    if not (_bot() and c):
        return False
    ok = True
    for chunk in [text[i:i + 3900] for i in range(0, len(text), 3900)] or [""]:
        d = dict(chat_id=c, text=chunk, disable_web_page_preview="true")
        if html:
            d["parse_mode"] = "HTML"
        r = _post(d)
        if html and not r.get("ok"):                              # bad markup -> send plain
            d.pop("parse_mode")
            r = _post(d)
        if not r.get("ok"):
            print("telegram send FAILED:", r.get("error_code"), r.get("description"), "|", chunk[:60], flush=True)
            ok = False
    return ok


def photo(path, caption=""):
    c = chat_id()
    if not (_bot() and c):
        return False
    with open(path, "rb") as f:
        api("sendPhoto", files={"photo": f}, chat_id=c, caption=caption[:1000], parse_mode="HTML")
    return True


def updates():
    r = api("getUpdates", timeout=0, allowed_updates='["message"]') or {}
    if not r.get("ok"):
        print("getUpdates failed:", r.get("error_code"), r.get("description"), flush=True)
    return r.get("result", [])


def ack(upd):
    if upd:
        api("getUpdates", offset=upd[-1]["update_id"] + 1, timeout=0)


def pair():
    if CHAT_F.exists() and chat_id():
        send("✅ Already paired with this chat.")
        print("already paired")
        return
    me = api("getMe") or {}
    print("bot:", "@" + str(me.get("result", {}).get("username")) if me.get("ok") else f"token refused: {me}", flush=True)
    wh = (api("getWebhookInfo") or {}).get("result", {})
    if wh.get("url"):
        print("webhook was set - removing it so messages can be read", flush=True)
        api("deleteWebhook")
    starts, end = [], time.time() + 5 * 60                       # wait up to 5 min for the owner's message
    while not starts and time.time() < end:
        ups = updates()
        starts = [u["message"] for u in ups if u.get("message", {}).get("chat", {}).get("type") == "private"]
        if not starts:
            time.sleep(5)
    if not starts:
        raise SystemExit("No message found - open YOUR bot (the name above), send /start, then run pair again.")
    c = str(starts[-1]["chat"]["id"])
    _crypt(c, CHAT_F)
    os.environ["TELEGRAM_CHAT_ID"] = c
    ack(updates())
    send("✅ <b>Paired.</b> This chat will get:\n• 8:30 am: the Kite login link (log in, then paste the page "
         "address here)\n• every paper trade the moment the system takes it, and every exit\n"
         "• after the close: the day's P&amp;L dashboard\nPaper trading only - no real orders are ever placed.")
    print("paired")


def login_link():
    key = os.environ["KITE_API_KEY"].strip()
    return f"https://kite.zerodha.com/connect/login?v=3&api_key={key}"


def try_login():
    """Read pasted messages from the owner's chat; on a Kite redirect link -> log in, store the token."""
    from .kite import extract_token, login
    c = chat_id()
    ups = updates()
    mine = [u["message"] for u in ups if str(u.get("message", {}).get("chat", {}).get("id")) == c]
    links = [m.get("text", "") for m in mine if "request_token=" in m.get("text", "")]
    ack(ups)
    if not links:
        return False
    try:
        tok = login(extract_token(links[-1]))
    except Exception as e:
        send(f"⚠️ Kite login failed: {str(e)[:200]}\nThe link works only once and for a few minutes - "
             f"open the login link again:\n{login_link()}", html=False)
        return False
    TOKEN_F.parent.mkdir(parents=True, exist_ok=True)
    _crypt(tok, TOKEN_F)
    send(f"✅ <b>Kite logged in</b> for {datetime.now(IST):%a %d %b}. The paper trader is running - "
         "you'll get every trade here.")
    return True


def morning():
    send("🔑 <b>Kite login - 2 steps</b>\n① Tap the link below and log in\n"
         "② The page shows an error - just copy its address (tap the address bar → copy) and paste it here\n"
         "I reply within seconds.\n\n" + login_link())
    listen(minutes=int(os.environ.get("LISTEN_MIN", "40")))


def listen(minutes=25):
    """Read the chat every 3 seconds (Telegram long-poll) until the pasted login arrives or time runs out."""
    end = time.time() + minutes * 60
    while time.time() < end:
        try:
            if try_login():
                return True
        except requests.exceptions.RequestException as e:      # a dropped Telegram/Kite connection must not end
            print("network error, retrying:", str(e)[:120], flush=True)   # the wait (8 Dec: crash at 08:58)
            time.sleep(10)
        time.sleep(3)
    return False


def poll():
    """Look for a pasted link (listening a few minutes); at ~9:12 and ~10:00 IST remind the owner if still not logged in."""
    if listen(minutes=int(os.environ.get("LISTEN_MIN", "4"))):
        return
    t = datetime.now(IST).time()
    if (t.hour == 9 and 8 <= t.minute <= 25) or (t.hour == 9 and t.minute >= 55) or (t.hour == 10 and t.minute <= 15):
        send("⏰ <b>Not logged in to Kite yet</b> - the paper trader is waiting. Log in and paste the page "
             "address here:\n" + login_link())


if __name__ == "__main__":
    {"pair": pair, "morning": morning, "poll": poll,
     "test": lambda: print(send("🔔 Test message from the paper trader."))}[sys.argv[1]]()
