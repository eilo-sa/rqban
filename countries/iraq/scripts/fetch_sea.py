#!/usr/bin/env python3
"""Northern Gulf watch for the Iraq room (owner, 25 Dec 2026): official UKMTO incidents off Basra, Umm Qasr and Khor al-Zubair
(ukmto.json in the room's work dir). Same file format as the other rooms."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts"))
import sea_watch as W
BOX = (28.8, 30.6, 47.4, 50.0)
if __name__ == "__main__":
    W.run([("ukmto", lambda: W.ukmto(BOX))])
