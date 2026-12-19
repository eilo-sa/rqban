"""Builds the cached place index (geo_index.cache) from geo_ye.tsv + ov_ye.tsv + ocha_ye.tsv + places_ye.json.
Runs in the geo lane with a long timeout; the minute-by-minute event and audit runs only read the cache, so a slow build
can never stall them. Does nothing when the cache is already up to date."""
import os, time, pickle, json, sys
import fetch_events as fe
t = time.time()
try:   # the stamp beside the cache says it is current: nothing to load or build (loading the whole index every 5 min was heavy)
    if os.path.isfile(fe.GI_CACHE) and json.load(open(fe.GI_CACHE + ".stamp")) == json.loads(json.dumps(fe.gi_stamp())):
        print("place index: up to date"); sys.exit(0)
except (OSError, ValueError): pass
try:
    c = pickle.load(open(fe.GI_CACHE, "rb"))
except Exception:
    c = None
gi = fe.geo_index(build=True)
print("place index: %d names (%s, %.1f s)" % (len(gi), "rebuilt" if (time.time() - t) > 1 or c is None else "up to date", time.time() - t))
