#!/usr/bin/env python3
"""«احذف من الموقع» (no network): a link removes the item at once from every published file of every country, the
next publish cannot bring it back, undo restores, only the owner's Telegram chat is obeyed, the button works."""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import takedown as T
ok = bad = 0
def chk(m, c):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("FAIL", m)
work, www = tempfile.mkdtemp(), tempfile.mkdtemp()
os.makedirs(os.path.join(work, "lebanon")); [os.makedirs(os.path.join(www, s, "data")) for s in ("yemen", "lebanon")]
W = lambda p, d: json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
R = lambda p: json.load(open(p, encoding="utf-8"))
BAD = {"id": "aaa111bbb222", "t": "2026-12-15T07:00:00Z", "s": "الجديد", "h": "النفايات تهدد الشوارع.. كيف نواجه الأزمة بعد تصعيد حزب الله", "url": "https://t.me/aljadeed_news/9001", "u": 1}
GOOD = {"id": "ccc333ddd444", "t": "2026-12-15T07:01:00Z", "s": "الحدث", "h": "مراسل الحدث: غارة إسرائيلية تستهدف كفرتبنيت جنوبي لبنان", "url": "https://t.me/alhadath_brk/144511", "u": 1}
EV = {"id": "e13f9061c00f", "title": BAD["h"], "url": BAD["url"], "type": "unrest"}
for d0 in (os.path.join(work, "lebanon"), os.path.join(www, "lebanon", "data")):
    W(os.path.join(d0, "breaking.json"), {"items": [BAD, GOOD]}); W(os.path.join(d0, "events.json"), {"items": [EV]})
W(os.path.join(www, "yemen", "data", "breaking.json"), {"items": [{"id": "y1", "h": "خبر يمني", "url": "https://t.me/AjaNews/1"}]})
slugs = ["yemen", "lebanon"]
n, msg = T.takedown(work, www, slugs, "t.me/aljadeed_news/9001?single", "owner")
chk("removed at once from ticker and map", n == 2 and "حُذف" in msg)
pub = R(os.path.join(www, "lebanon", "data", "breaking.json"))["items"]
chk("only the named item", [x["id"] for x in pub] == ["ccc333ddd444"] and R(os.path.join(www, "lebanon", "data", "events.json"))["items"] == [])
chk("work copy cleaned too", [x["id"] for x in R(os.path.join(work, "lebanon", "breaking.json"))["items"]] == ["ccc333ddd444"])
chk("other country untouched", len(R(os.path.join(www, "yemen", "data", "breaking.json"))["items"]) == 1)
# the next fetch brings it back in the work file: the publish copy filters it out (same text under a new id, too)
src = os.path.join(work, "lebanon", "breaking.json"); W(src, {"items": [dict(BAD, id="zzz999", url="https://t.me/aljadeed_news/9002"), GOOD]})
dst = os.path.join(www, "lebanon", "data", ".breaking.json.tmp"); T.copy_filtered(src, dst, work)
chk("cannot come back with the next fetch", [x["id"] for x in R(dst)["items"]] == ["ccc333ddd444"])
chk("plain copy for other files", T.copy_filtered(src, os.path.join(www, "x.txt"), work) == 0)
chk("listing", "النفايات" in T.listing(work))
chk("undo", "أُلغي" in T.undo(work, "https://t.me/aljadeed_news/9001", "owner") and T.load(work) == [])
T.copy_filtered(src, dst, work); chk("after undo it publishes again", len(R(dst)["items"]) == 2)
# Telegram: owner's chat only
chat = "-100500"
r = T.handle({"message": {"chat": {"id": 999}, "text": "/del https://t.me/alhadath_brk/144511"}}, work, www, slugs, chat)
chk("stranger ignored", r == [] and T.load(work) == [])
r = T.handle({"message": {"chat": {"id": -100500}, "from": {"id": 7}, "text": "احذف https://t.me/alhadath_brk/144511"}}, work, www, slugs, chat)
chk("owner /del", r and "حُذف" in r[0][1]["text"] and R(os.path.join(www, "lebanon", "data", "breaking.json"))["items"] == [])
r = T.handle({"message": {"chat": {"id": -100500}, "text": "/del"}}, work, www, slugs, chat)
chk("missing link -> help", "رابط" in r[0][1]["text"])
r = T.handle({"message": {"chat": {"id": -100500}, "text": "تراجع https://t.me/alhadath_brk/144511"}}, work, www, slugs, chat)
chk("owner undo", "أُلغي" in r[0][1]["text"])
r = T.handle({"callback_query": {"id": "q1", "from": {"id": 7}, "message": {"chat": {"id": -100500}}, "data": "td|https://t.me/AjaNews/1"}}, work, www, slugs, chat)
chk("button deletes", r[0][0] == "answerCallbackQuery" and R(os.path.join(www, "yemen", "data", "breaking.json"))["items"] == [])
r = T.handle({"callback_query": {"id": "q2", "message": {"chat": {"id": 1}}, "data": "td|x"}}, work, www, slugs, chat)
chk("button from another chat ignored", r == [])
chk("too short key refused", T.takedown(work, www, slugs, "ab", "x")[0] == 0)
for t in ["/del https://t.me/a/1", "del https://t.me/a/1", "/delhttps://t.me/a/1", "del/ https://t.me/a/1", "del/https://t.me/a/1", "احذف https://t.me/a/1", "/del@rqban_bot https://t.me/a/1"]:
    chk("delete command form: " + t, bool(T.DEL.match(t)) and not T.LIST.match(t))
for t in ["/deleted", "deleted/", "deleted", "المحذوفات"]: chk("list form: " + t, bool(T.LIST.match(t)) and not T.DEL.match(t))
chk("undo form", bool(T.UNDO.match("undo https://t.me/a/1")) and bool(T.UNDO.match("تراجع https://t.me/a/1")))
chk("ordinary text is not a command", not T.DEL.match("delta force") and not T.DEL.match("حذفوا الخبر"))

W(os.path.join(www, "yemen", "data", "breaking.json"), {"items": [{"id": "y2", "h": "خبر يمني ثان خاطئ تماماً", "url": "https://t.me/AjaNews/2"}, {"id": "y3", "h": "خبر سليم", "url": "https://t.me/AjaNews/3"}]})
rep = {"text": "🟡 أخبار لم تُضف\n1) الجزيرة\nhttps://t.me/AjaNews/2\n2) الحدث\nhttps://t.me/alhadath/54623\n3) مكرر https://t.me/AjaNews/2"}
r = T.handle({"message": {"chat": {"id": -100500}, "text": "/del", "reply_to_message": rep}}, work, www, slugs, chat)
chk("reply /del deletes every link of the report", len(r) == 1 and "2 رابط" in r[0][1]["text"] and [x["id"] for x in R(os.path.join(www, "yemen", "data", "breaking.json"))["items"]] == ["y3"])
r = T.handle({"message": {"chat": {"id": -100500}, "text": "/undo", "reply_to_message": rep}}, work, www, slugs, chat)
chk("reply /undo", "أُلغي" in r[0][1]["text"] and not any(x.get("url") == "https://t.me/AjaNews/2" for x in T.load(work)))


# ---- «انشر»: owner override of a rejected deploy (reply to the notice, a button, or the code typed)
got = []
T.DEPLOY_HOOK = lambda ref: got.append(ref) or "تم " + ref
NOTE = "📦 النشر — لم يتم ⛔\nرمز النشر: 592310e\nسبب عدم النشر:"
r = T.handle({"message": {"chat": {"id": -100500}, "text": "انشر", "reply_to_message": {"text": NOTE}}}, work, www, slugs, chat)
chk("«انشر» as a reply takes the code from the notice", got == ["592310e"] and "تم 592310e" in r[0][1]["text"])
r = T.handle({"message": {"chat": {"id": -100500}, "text": "/deploy 1a2b3c4"}}, work, www, slugs, chat)
chk("deploy with the code typed", got[-1] == "1a2b3c4")
r = T.handle({"message": {"chat": {"id": -100500}, "text": "انشره"}}, work, www, slugs, chat)
chk("«انشر» with no code and no reply explains how", len(got) == 2 and "ردّ بكلمة" in r[0][1]["text"])
r = T.handle({"callback_query": {"id": "q9", "from": {"id": 7}, "message": {"chat": {"id": -100500}}, "data": "dp|592310e0abcd"}}, work, www, slugs, chat)
chk("the button deploys", got[-1] == "592310e0abcd" and r[0][0] == "answerCallbackQuery")
n = len(got); T.handle({"message": {"chat": {"id": 12345}, "text": "انشر 592310e"}}, work, www, slugs, chat); T.handle({"callback_query": {"id": "q", "message": {"chat": {"id": 12345}}, "data": "dp|592310e"}}, work, www, slugs, chat)
chk("anyone but the owner's chat is ignored", len(got) == n)
print("takedown checks: ok", ok, "fail", bad); sys.exit(1 if bad else 0)
