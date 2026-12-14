"""Builds the cached place index (geo_index.cache) from geo_ye.tsv + ov_ye.tsv + ocha_ye.tsv + places_ye.json.
Runs in the geo lane with a long timeout; the minute-by-minute event and audit runs only read the cache, so a slow build
can never stall them. Does nothing when the cache is already up to date."""
import os, time, pickle
import fetch_events as fe
t = time.time()
try:
    c = pickle.load(open(fe.GI_CACHE, "rb"))
except Exception:
    c = None
gi = fe.geo_index(build=True)
print("place index: %d names (%s, %.1f s)" % (len(gi), "rebuilt" if (time.time() - t) > 1 or c is None else "up to date", time.time() - t))
