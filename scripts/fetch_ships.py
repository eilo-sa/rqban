#!/usr/bin/env python3
"""Ships in the Red Sea / Bab al-Mandab / Gulf of Aden from AISStream (free, needs AISSTREAM_KEY secret).
Listens ~60s to the live AIS websocket, merges with ships seen in the last 2 hours. Writes ships.json."""
import asyncio, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ksa import in_ksa
from datetime import datetime, timezone
KEY = os.environ.get("AISSTREAM_KEY", "").strip()
OUT = "ships.json"
BOX = [[[10.0, 38.0], [20.5, 56.0]]]  # [[lat,lon],[lat,lon]]
LISTEN, KEEP = 60, 7200
if not KEY:
    print("AISSTREAM_KEY not set; skipping."); sys.exit(0)
import websockets
def kind(t):
    t = t or 0
    return "tanker" if 80 <= t <= 89 else "cargo" if 70 <= t <= 79 else "war" if t in (35, 55) else "pax" if 60 <= t <= 69 else "fish" if t == 30 else "other"
try: old = {s["mmsi"]: s for s in json.load(open(OUT)).get("ships", [])}
except Exception: old = {}
now = time.time()
S = {k: v for k, v in old.items() if now - v.get("ts", 0) < KEEP}
static = {}
async def run():
    async with websockets.connect("wss://stream.aisstream.io/v0/stream", open_timeout=20) as ws:
        await ws.send(json.dumps({"APIKey": KEY, "BoundingBoxes": BOX,
                                  "FilterMessageTypes": ["PositionReport", "StandardClassBPositionReport", "ShipStaticData"]}))
        end = time.time() + LISTEN; n = 0
        while time.time() < end:
            try: raw = await asyncio.wait_for(ws.recv(), timeout=end - time.time())
            except asyncio.TimeoutError: break
            m = json.loads(raw); n += 1
            if "error" in m: print("error", m["error"]); return n
            md, typ = m.get("MetaData", {}), m.get("MessageType")
            body = m.get("Message", {}).get(typ, {})
            mmsi = str(md.get("MMSI") or body.get("UserID") or "")
            if not mmsi: continue
            if typ == "ShipStaticData":
                static[mmsi] = {"t": body.get("Type"), "to": (body.get("Destination") or "").strip(), "name": (body.get("Name") or "").strip()}
                continue
            la, lo = body.get("Latitude"), body.get("Longitude")
            if la is None or abs(la) > 90: continue
            s = S.get(mmsi, {"mmsi": mmsi})
            s.update({"name": (md.get("ShipName") or s.get("name") or "").strip(), "lat": round(la, 4), "lon": round(lo, 4),
                      "kt": round(body.get("Sog") or 0, 1), "cog": round(body.get("Cog") or 0),
                      "hdg": body.get("TrueHeading") if (body.get("TrueHeading") or 511) != 511 else None, "ts": int(time.time())})
            S[mmsi] = s
        return n
try:
    n = asyncio.run(run())
except Exception as e:
    print("stream failed", e); sys.exit(0)
for mmsi, st in static.items():
    if mmsi in S:
        S[mmsi]["k"] = kind(st["t"]); S[mmsi]["to"] = st["to"] or S[mmsi].get("to", "")
        if st["name"]: S[mmsi]["name"] = st["name"]
# warships / law enforcement are never shown, nor any vessel inside Saudi waters (ksa.py)
ships = sorted((s for s in S.values() if s.get("k") != "war" and not in_ksa(s["lat"], s["lon"])), key=lambda s: -s["ts"])
for s in ships: s.setdefault("k", "other"); s.setdefault("to", "")
json.dump({"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "source": "AISStream", "n": len(ships), "ships": ships},
          open(OUT, "w"), ensure_ascii=False, indent=1)
print("messages", n, "ships", len(ships), "new static", len(static))
