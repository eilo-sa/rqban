"""The news sources the owner approved BY NAME. Nothing is fetched, and no deploy passes the gate, with a channel that is not here
(scripts/test_approved_sources.py). Owner, 2 Jan 2027, after France 24 and DW Arabic had been added without his approval:
only Yemen's list everywhere, plus the three Lebanese outlets in Lebanon. A name is added here only after the owner said yes to that very name; his own additions in the dashboard are his approval."""
SHARED = {"alhadath_brk": "الحدث", "alhadath": "الحدث", "alarabiya": "العربية", "ajanews": "الجزيرة", "aljazeerabrk": "الجزيرة عاجل", "asharqnews": "الشرق"}
LEBANON = {"lbci_news": "LBCI", "aljadeed_news": "الجديد", "mtvlebanonnews": "MTV لبنان"}   # owner, 13 Dec 2026, Lebanon room only
# alert feeds, separate from the news, for alerts only. Owner, 2 Jan 2027, approved the two tables (alerts, news) as sent to him: the Saudi civil
# defence; the Israeli Home Front Command, with tzevaadom (not Telegram) as its fallback; the Qatari news agency; Kuwait, Bahrain, the Emirates,
# Jordan, Oman and Iraq from the four shared news outlets only; no alert source for Iran
ALERTS = {"saudidcd": "الدفاع المدني السعودي", "pikudhaoref_all": "الجبهة الداخلية الإسرائيلية", "qatarnewsagency": "وكالة الأنباء القطرية"}
ALERT_FILES = ("fetch_civil.py", "fetch_region.py", "fetch_sirens.py")
ALL = {**SHARED, **LEBANON, **ALERTS}

def keep_events(old, names):
    """old map events without what unapproved outlets reported: an event told only by them leaves; one an approved outlet also told stays under that outlet"""
    out = []
    for e in old:
        src = [s for s in (e.get("srcs") or [e.get("src")]) if s in names]
        if not src: continue
        if e.get("src") not in names or len(src) != len(e.get("srcs") or [1]): e = dict(e, srcs=src, src=e["src"] if e.get("src") in names else src[0])
        out.append(e)
    return out
