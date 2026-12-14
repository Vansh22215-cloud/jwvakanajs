"""R03 fnostocks.ban_list(): no HTTP status check - a 403 / HTML page or a network error both give 'no bans'."""
import algo.fnostocks as F
class R:
    status_code = 403
    text = "<html>\n<body>Access Denied</body>\n</html>"
F.requests.get = lambda *a, **k: R()
print("403 page ->", F.ban_list())
def boom(*a, **k): raise ConnectionError("x")
F.requests.get = boom
print("network error ->", F.ban_list())
