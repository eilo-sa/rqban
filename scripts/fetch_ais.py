#!/usr/bin/env python3
"""Ships in the Bab el-Mandeb area from AISStream.io (free key, secret AISSTREAM_API_KEY).
AISStream is a WebSocket firehose fed by volunteer AIS receivers, so each run listens to a small
bounding box for LISTEN seconds, merges what it heard into ships.json (same format the page reads)
and exits. Coverage near Yemen depends on receivers, hence the dbg block (messages / ships heard).
Stdlib only: the runner cannot install packages."""
import base64, json, os, socket, ssl, struct, sys, time, urllib.parse
from datetime import datetime, timezone

OUT, KEEP = "ships.json", 3 * 3600
KEY = os.environ.get("AISSTREAM_API_KEY", "").strip()
if not KEY: sys.exit(0)
URL = os.environ.get("AIS_URL") or "wss://stream.aisstream.io/v0/stream"
LISTEN = float(os.environ.get("AIS_LISTEN") or 75)
try: LAT0, LON0, LAT1, LON1 = [float(x) for x in (os.environ.get("AIS_BOX") or "11.4,42.0,13.8,44.6").split(",")]
except Exception: LAT0, LON0, LAT1, LON1 = 11.4, 42.0, 13.8, 44.6

def ws_connect(url):
    u = urllib.parse.urlparse(url); tls = u.scheme == "wss"
    host, port = u.hostname, u.port or (443 if tls else 80)
    s = socket.create_connection((host, port), timeout=15)
    if tls: s = ssl.create_default_context().wrap_socket(s, server_hostname=host)
    key = base64.b64encode(os.urandom(16)).decode()
    s.sendall(("GET %s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
               "Sec-WebSocket-Version: 13\r\nUser-Agent: rqban-feed/1.0\r\n\r\n" % ((u.path or "/") + (("?" + u.query) if u.query else ""), host, key)).encode())
    buf = b""
    while b"\r\n\r\n" not in buf:
        c = s.recv(4096)
        if not c: raise IOError("closed during handshake")
        buf += c
    head, _, rest = buf.partition(b"\r\n\r\n")
    if b" 101 " not in head.split(b"\r\n")[0] + b" ": raise IOError("handshake refused: " + head.split(b"\r\n")[0].decode(errors="replace"))
    return s, rest

def ws_send(s, data, op=0x1):
    p = data.encode() if isinstance(data, str) else data; m = os.urandom(4); n = len(p)
    h = bytes([0x80 | op]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack(">H", n) if n < 65536 else bytes([0x80 | 127]) + struct.pack(">Q", n))
    s.sendall(h + m + bytes(b ^ m[i % 4] for i, b in enumerate(p)))

def ws_messages(s, buf, deadline):
    """Yield text messages until the deadline or the server closes."""
    def need(n):
        nonlocal buf
        while len(buf) < n:
            if time.time() > deadline: raise TimeoutError
            try: c = s.recv(65536)
            except (socket.timeout, ssl.SSLWantReadError): continue
            if not c: raise EOFError
            buf += c
        out, buf = buf[:n], buf[n:]
        return out
    s.settimeout(3); frag = b""
    while time.time() < deadline:
        try:
            b1, b2 = need(2)
            n = b2 & 0x7F
            if n == 126: n = struct.unpack(">H", need(2))[0]
            elif n == 127: n = struct.unpack(">Q", need(8))[0]
            mk = need(4) if b2 & 0x80 else None
            p = need(n) if n else b""
            if mk: p = bytes(b ^ mk[i % 4] for i, b in enumerate(p))
        except (TimeoutError, EOFError): return
        op = b1 & 0x0F
        if op == 0x8: return
        if op == 0x9: ws_send(s, p, 0xA); continue
        if op in (0x1, 0x0):
            frag += p
            if b1 & 0x80:
                yield frag.decode("utf-8", "replace"); frag = b""

def kind(at):
    if not at: return "other"
    return "tanker" if 80 <= at <= 89 else "cargo" if 70 <= at <= 79 else "war" if at in (35, 55) else "pax" if 60 <= at <= 69 else "fish" if at == 30 else "other"

def ts(t):
    try: return int(datetime.strptime((t or "")[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp())
    except Exception: return int(time.time())

try: old = {s["mmsi"]: s for s in json.load(open(OUT)).get("ships", [])}
except Exception: old = {}
now = time.time()
S = {k: v for k, v in old.items() if now - v.get("ts", 0) < KEEP}
static, msgs, err = {}, 0, ""
try:
    s, rest = ws_connect(URL)
    ws_send(s, json.dumps({"APIKey": KEY, "BoundingBoxes": [[[LAT0, LON0], [LAT1, LON1]]], "FilterMessageTypes": ["PositionReport", "ShipStaticData"]}))
    for raw in ws_messages(s, rest, time.time() + LISTEN):
        try: m = json.loads(raw)
        except Exception: continue
        if m.get("error"): err = str(m["error"])[:120]; break
        msgs += 1; md = m.get("MetaData") or {}; mmsi = md.get("MMSI"); body = m.get("Message") or {}
        if not mmsi: continue
        if m.get("MessageType") == "ShipStaticData":
            d = body.get("ShipStaticData") or {}
            static[mmsi] = {"at": d.get("Type") or 0, "to": (d.get("Destination") or "").strip(), "imo": d.get("ImoNumber") or None, "name": (d.get("Name") or "").strip()}
        elif m.get("MessageType") == "PositionReport":
            p = body.get("PositionReport") or {}
            if md.get("latitude") is None or md.get("longitude") is None: continue
            cog = p.get("Cog"); cog = 0 if cog is None or cog >= 360 else cog
            prev = S.get(mmsi, {})
            S[mmsi] = {"mmsi": mmsi, "name": (md.get("ShipName") or prev.get("name") or "").strip(), "imo": prev.get("imo"), "at": prev.get("at", 0),
                       "k": prev.get("k", "other"), "lat": round(md["latitude"], 4), "lon": round(md["longitude"], 4),
                       "kt": round(min(p.get("Sog") or 0, 102), 1), "cog": round(cog), "nav": p.get("NavigationalStatus"),
                       "ts": ts(md.get("time_utc")), "to": prev.get("to", ""), "flag": "", "vt": None}
    try: s.close()
    except Exception: pass
except Exception as e:
    err = (type(e).__name__ + ": " + str(e))[:160]
for mmsi, d in static.items():
    if mmsi in S:
        S[mmsi].update({"at": d["at"] or S[mmsi].get("at", 0), "k": kind(d["at"]) if d["at"] else S[mmsi]["k"], "to": d["to"] or S[mmsi]["to"],
                        "imo": d["imo"] or S[mmsi]["imo"], "name": S[mmsi]["name"] or d["name"]})
print("ais: msgs", msgs, "ships", len(S), "err", err or "-")
ships = sorted(S.values(), key=lambda x: -x["ts"])
json.dump({"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "source": "AISStream", "n": len(ships),
           "dbg": {"msgs": msgs, "box": [LAT0, LON0, LAT1, LON1], "listen_s": LISTEN, "err": err}, "ships": ships},
          open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved", len(ships))
