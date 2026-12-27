#!/usr/bin/env python3
"""Strait of Hormuz watch for the Iran room (owner, 25 Dec 2026). Writes, in the room's work dir:
  ukmto.json     official UKMTO incidents in the Gulf, the strait and the Gulf of Oman (45 days)
  transits.json  daily ship transits through the strait (IMF PortWatch), against the normal before the war (2025)
  weekly.json    the latest official UKMTO weekly report (the page computes its own threat indicator from ukmto.json)
The page reuses Yemen's sea layer and transit panel for these files."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts"))
import sea_watch as W
BOX = (22.0, 30.6, 47.8, 61.5)   # Arabian Gulf + Strait of Hormuz + Gulf of Oman
if __name__ == "__main__":
    W.run([("ukmto", lambda: W.ukmto(BOX)),
           ("transits", lambda: W.transits("مضيق هرمز", "(portname LIKE '%Hormuz%' OR portid='chokepoint6')", "2025-01-01", "2026-02-27", "2025")),
           ("weekly", W.weekly)])
