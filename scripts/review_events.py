#!/usr/bin/env python3
"""Yemen lane of the second reader (review_core.py): reads new Yemen events with Claude Haiku and corrects place / kind."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import review_core
if __name__ == "__main__": review_core.run("yemen")
