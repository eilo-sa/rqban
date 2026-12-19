"""Web Push without third-party packages (the droplet never installs software by itself).

We send *payload-less* pushes: the browser's service worker (sw.js) wakes up, fetches the latest alerts from /api/admin/push/feed and shows them.
That needs only the VAPID signature (ES256 = ECDSA over P-256 + SHA-256), implemented here in pure Python and verified against the
`cryptography` package in the tests."""
import base64, hashlib, json, os, secrets, time, urllib.parse, urllib.request

P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
A = P - 3
B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
     0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)

def _inv(x, m): return pow(x, -1, m)

def _add(p, q):
    if p is None: return q
    if q is None: return p
    if p[0] == q[0] and (p[1] + q[1]) % P == 0: return None
    if p == q: l = (3 * p[0] * p[0] + A) * _inv(2 * p[1], P) % P
    else: l = (q[1] - p[1]) * _inv(q[0] - p[0], P) % P
    x = (l * l - p[0] - q[0]) % P
    return (x, (l * (p[0] - x) - p[1]) % P)

def _mul(k, pt):
    r = None
    while k:
        if k & 1: r = _add(r, pt)
        pt = _add(pt, pt); k >>= 1
    return r

def b64u(b): return base64.urlsafe_b64encode(b).decode().rstrip("=")
def unb64u(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

def new_private():
    while True:
        d = secrets.randbelow(N - 1) + 1
        if 0 < d < N: return d

def public_bytes(d):
    x, y = _mul(d, G)
    return b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big")

def sign(d, msg):
    """ECDSA P-256 / SHA-256, returns r||s (64 bytes, as JWS ES256 wants)"""
    z = int.from_bytes(hashlib.sha256(msg).digest(), "big")
    while True:
        k = secrets.randbelow(N - 1) + 1
        x, _ = _mul(k, G); r = x % N
        if not r: continue
        s = _inv(k, N) * (z + r * d) % N
        if not s: continue
        if s > N // 2: s = N - s      # low-S, accepted everywhere
        return r.to_bytes(32, "big") + s.to_bytes(32, "big")

def vapid_jwt(d, audience, sub="https://rqban.app", ttl=12 * 3600):
    h = b64u(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    c = b64u(json.dumps({"aud": audience, "exp": int(time.time()) + ttl, "sub": sub}, separators=(",", ":")).encode())
    return h + "." + c + "." + b64u(sign(d, (h + "." + c).encode()))

# the signed VAPID header is the same for every device of one push service: it is signed once an hour per service (it stays
# valid 12 h), not once per device, so an alert to thousands of devices costs no CPU and is not slowed down
_AUTH = {}
def _auth(d, aud):
    now = time.time(); c = _AUTH.get((d, aud))
    if c and now - c[0] < 3600: return c[1]
    a = "vapid t=%s, k=%s" % (vapid_jwt(d, aud), b64u(public_bytes(d))); _AUTH[(d, aud)] = (now, a); return a

# only real browser push services (the server must never POST to an arbitrary address a client hands us)
_HOSTS = ("web.push.apple.com", "fcm.googleapis.com", "updates.push.services.mozilla.com", "push.services.mozilla.com", "notify.windows.com")
def endpoint_ok(url):
    try:
        u = urllib.parse.urlparse(url)
        if os.environ.get("RQ_PUSH_ALLOW_ANY") == "1": return u.scheme in ("http", "https") and bool(u.hostname)
        return u.scheme == "https" and any(u.hostname == h or u.hostname.endswith("." + h) for h in _HOSTS) and len(url) < 1200
    except Exception: return False

def load_private(path):
    try: return int(open(path).read().strip(), 16)
    except Exception:
        d = new_private(); fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f: f.write("%064x" % d)
        return d

def send(d, endpoint, ttl=900, timeout=15):
    """one payload-less push. Returns the HTTP status (201 = accepted; 404/410 = the subscription is gone)"""
    u = urllib.parse.urlparse(endpoint); aud = "%s://%s" % (u.scheme, u.netloc)
    auth = _auth(d, aud)
    req = urllib.request.Request(endpoint, data=b"", method="POST",
                                 headers={"Authorization": auth, "TTL": str(ttl), "Urgency": "high", "Content-Length": "0"})
    try:
        return urllib.request.urlopen(req, timeout=timeout).status
    except urllib.error.HTTPError as e: return e.code
    except Exception: return 0
