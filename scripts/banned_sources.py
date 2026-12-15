"""Permanently banned sources (owner's decision, 15 Dec 2026): never fetched, never shown, never allowed back.
Only the approved sources are used. Checked by channel handle AND by displayed name, so a re-added copy under another
handle, a saved dashboard list or an old stored item is still refused. server/admin.py keeps an identical copy (test_channels checks)."""
import re
BANNED_CH = {"almasdaronline"}
BANNED_NAME = re.compile(r"المصدر\s*[أاإ]?ونلاين|المصدر\s*أون\s*لاين|almasdar", re.I)

def banned(ch="", name="", url=""):
    return (str(ch or "").lstrip("@").lower() in BANNED_CH) or bool(BANNED_NAME.search(" ".join(str(x or "") for x in (ch, name, url))))
