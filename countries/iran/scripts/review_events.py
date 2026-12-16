#!/usr/bin/env python3
"""Iran lane of the second reader (scripts/review_core.py): reads new Iran events with Claude Haiku and checks place / kind.
Coordinates always come from places_ir.json (ir_events.place), never from the model. Shadow/apply mode follows server/control.json."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "..", "scripts")]
import review_core
if __name__ == "__main__": review_core.run("iran")
