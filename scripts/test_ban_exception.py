"""Owner exception: «أنصار الله» inside trusted-source text is not a ban reason; hostile wording still is."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_ticker as F
bad = 0
def chk(n, c):
    global bad
    print(("ok   " if c else "FAIL ") + n); bad += (not c)
chk("saada item passes", not F.BAN.search("وسائل إعلام تابعة لأنصار الله الحوثيين: هجوم يستهدف منطقة آل الصيفي بمديرية سحار في صعدة"))
chk("wording alone never bans (vetted sources)", not F.BAN.search("العدو السعودي يقصف صعدة"))
chk("wording filter can be restored", (setattr(F.BAN,"BAN_TEXT",True), bool(F.BAN.search("مرتزقة")), setattr(F.BAN,"BAN_TEXT",False))[1])
chk("an approved channel quoting any outlet passes", not F.owner_rejects("قناة المسيرة: غارات على صنعاء"))
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "countries"); sys.path.insert(0, os.path.join(R, "iran", "scripts")); sys.path.insert(0, os.path.join(R, "lebanon", "scripts"))
import ir_events as IE, lb_common as LB
chk("iran: heard sounds is an event", IE.kind("سماع دوي انفجارات في طهران") == "boom" and IE.kind("أنباء عن سماع أصوات قوية في بندر عباس") == "boom")
chk("lebanon: wording alone not banned", not LB.banned("العدو الإسرائيلي قصف الجنوب"))
sys.exit(1 if bad else 0)
