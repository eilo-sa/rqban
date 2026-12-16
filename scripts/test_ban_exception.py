"""Owner exception: «أنصار الله» inside trusted-source text is not a ban reason; hostile wording still is."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_ticker as F
bad = 0
def chk(n, c):
    global bad
    print(("ok   " if c else "FAIL ") + n); bad += (not c)
chk("saada item passes", not F.BAN.search("وسائل إعلام تابعة لأنصار الله الحوثيين: هجوم يستهدف منطقة آل الصيفي بمديرية سحار في صعدة"))
chk("hostile wording banned", bool(F.BAN.search("العدو السعودي يقصف صعدة")))
chk("mercenaries banned even with the phrase", bool(F.BAN.search("مرتزقة أنصار الله")))
chk("Houthi outlet still banned", bool(F.HOUSRC.search("المسيرة نت")))
sys.exit(1 if bad else 0)
