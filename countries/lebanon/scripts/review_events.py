#!/usr/bin/env python3
"""Lebanon lane of the second reader (scripts/review_core.py): reads new Lebanon events with Claude Haiku and corrects place / kind."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "..", "scripts")]
import review_core
if __name__ == "__main__": review_core.run("lebanon")
