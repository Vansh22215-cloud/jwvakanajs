"""R04 Kite._get retries 429/5xx but not connection errors / timeouts: one reset kills the run."""
import algo.kite as K
n = {"calls": 0}
def boom(*a, **k):
    n["calls"] += 1
    raise K.requests.exceptions.ConnectionError("reset by peer")
K.requests.get = boom
k = K.Kite("tok", api_key="key", rate=1000)
try:
    k._get("/quote/ltp", {})
except Exception as e:
    print(type(e).__name__, "after", n["calls"], "attempt(s)")
