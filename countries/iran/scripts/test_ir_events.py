#!/usr/bin/env python3
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ir_events as E
bad = []
def chk(name, ok):
    if not ok: bad.append(name)
K = lambda s: E.kind(s)
chk("strike", K("غارات جوية تستهدف موقعا قرب أصفهان") == "strike")
chk("intercept", K("الدفاع الجوي الإيراني يتصدى لأهداف معادية في سماء طهران") == "intercept")
chk("blast", K("انفجار في مدينة شيراز") == "blast")
chk("heard-only is boom", K("دوي انفجار في مدينة شيراز") == "boom")
chk("fire", K("اندلاع حريق في مصفاة عبادان") == "fire")
chk("protest", K("احتجاجات في مشهد وتبريز") == "protest")
chk("outage", K("انقطاع الكهرباء في الأهواز") == "outage")
chk("naval", K("انفجار ناقلة نفط في مضيق هرمز") == "naval")
# shipping watch (owner, 25 Dec 2026)
chk("seize", K("احتجاز ناقلة نفط في مضيق هرمز") == "seize")
chk("boarding", K("UKMTO: صعود مسلحين على سفينة تجارية قبالة الفجيرة") == "seize")
chk("gnss", K("تحذير من تشويش على أنظمة تحديد المواقع للسفن في مضيق هرمز") == "gnss")
chk("sea drone", K("زورق مسير يستهدف ناقلة قرب خورفكان") == "naval")
chk("turned back", K("تراجع ناقلتين عن عبور مضيق هرمز بعد تحذيرات") == "naval")
chk("port hit", K("انفجار في ميناء الفجيرة بعد هجوم بمسيرة") == "naval")
chk("not a ship: people held", K("احتجاز ناشطين في طهران") is None)
chk("threat to close is not an event", K("إيران تهدد بإغلاق مضيق هرمز") is None)
e = E.event("الحرس الثوري يعلن انفجار 3 ناقلات نفط في مضيق هرمز بألغام"); chk("irgc claim", e and e["claim"] == "irgc")
e = E.event("الحرس الثوري: ارتطام ناقلة بلغم بحري شمالي جزيرة أم الغنم"); chk("irgc claim (colon) + omani island", e and e["claim"] == "irgc" and "(عُمان)" in e["place"]["ar"])
e = E.event("مقذوف يصيب ناقلة قبالة ليما في عُمان"); chk("no claim without the irgc", e and e["claim"] is None and "ليما" in e["place"]["ar"])
e = E.event("حريق في جزيرة أبو موسى بعد انفجار"); chk("abu musa is named emirati", e and e["place"]["ar"] == "جزيرة أبو موسى الإماراتية")
# statements / stances are NOT events
chk("threat", K("خامنئي يهدد برد قاسٍ على إسرائيل") is None)
chk("talks", K("مفاوضات بين طهران وواشنطن في مسقط") is None)
chk("analysis", K("محلل: إيران قد تغلق مضيق هرمز") is None)
# but a statement that carries an incident stays
chk("live in talk", K("الحرس الثوري: غارة إسرائيلية استهدفت منشأة قرب أصفهان") == "strike")
# placing
e = E.event("دوي انفجار في مدينة شيراز")
chk("place shiraz", e and e["place"] and abs(e["place"]["lat"] - 29.6) < 0.5)
e = E.event("غارة على نطنز")
chk("place natanz", e and e["place"] and "نطنز" in e["place"]["ar"])
e = E.event("انفجار في شيراز وتبريز")
chk("two places skipped", e and e["place"] is None)
e = E.event("انفجار في مكان مجهول")
chk("unknown skipped", e and e["place"] is None)
chk("actors", E.actors("الجيش الإسرائيلي والحرس الثوري") == ["الحرس الثوري", "إسرائيل"])
chk("no colouring", all("شرعي" not in v and "ميليشيا" not in v for v in E.LABEL.values()))
# found by the first real-news trial (15 Dec 2026)
chk("stance on hormuz is not an event", K("أمين المجلس الأعلى للأمن القومي الإيراني: متمسكون بموقفنا وشروطنا للتفاوض بشأن فتح مضيق هرمز") is None)
chk("mines hit tankers", K("الحرس الثوري الإيراني يعلن إصابة 8 ناقلات نفط بألغام بحرية شرقي مضيق هرمز") == "naval")
chk("houthi item is not Iran", K("السعودية تعلن إحباط هجوم حوثي على الرياض وإيران تهدد باستهداف السفن") is None)
chk("diplomat statement", K("المتحدث باسم الخارجية الفرنسية: نعمل على إعادة الوضع الطبيعي للملاحة في مضيق هرمز") is None)
chk("summit is not an event", K("ترمب: ناقشنا في قمة مجموعة العشرين قضايا إيران") is None)
# owner, 22 Dec (Hormuz is the priority): drones destroyed, attacks on Iranian towns, tanker hits, round-ups, exact places
PL = lambda s: (E.event(s) or {}).get("place") and E.event(s)["place"]["ar"]
chk("drone destroyed", K("الجيش الإيراني: تدمير طائرة أمريكية مسيرة من نوع إم كيو إم ١٧٠ غربي مضيق هرمز") == "intercept")
chk("attack on jask", K("الحرس الثوري الإيراني: استهدفنا موقعا أمريكيا في قاعدة علي السالم بالكويت ردا على عدوان أمريكي فاشل على جاسك") == "strike"
    and PL("الحرس الثوري الإيراني: استهدفنا موقعا أمريكيا في قاعدة علي السالم بالكويت ردا على عدوان أمريكي فاشل على جاسك") == "جاسك")
chk("tanker hit by projectile is naval", K("هيئة بحرية بريطانية: إخماد حريق في ناقلة بعد تعرضها لمقذوف مجهول في مضيق هرمز") == "naval")
chk("ship master report is naval", K("هيئة عمليات التجارة البحرية البريطانية: ربان سفينة في مضيق هرمز أفاد بتعرضها لضربة من مقذوف مجهول ما أدى لحريق") == "naval")
chk("tankers ablaze after explosions is naval, not heard-only", K("إعلام إيراني: اشتعال نيران ب4 ناقلات نفط عقب انفجارات في مضيق هرمز") == "naval")
chk("round-up of two days is not a new event", K("أعلنت إيران في بيانين منفصلين يومي الأحد والاثنين أن 3 ناقلات نفط اشتعلت فيها النيران بعد اصطدامها بألغام في مضيق هرمز") is None)
chk("warship moving", K("مدمرة إيرانية تعبر مضيق هرمز باتجاه خليج عمان") == "mov" and PL("مدمرة إيرانية تعبر مضيق هرمز باتجاه خليج عمان") == "مضيق هرمز")
chk("safadasht, not tehran", PL("رئيس جهاز القضاء بمحافظة طهران: مقتل شخصين في انفجار سيارة في منطقة صفا دشت غربي العاصمة") == "صفادشت")
chk("two cities stay unplaced", PL("انفجار في طهران وأصفهان") is None)
chk("heard only stays boom", K("سماع دوي انفجارات في بندر عباس") == "boom")
# one incident = one pin across fetches
import importlib.util as _iu
_sp = _iu.spec_from_file_location("ir_fetch_events", os.path.join(os.path.dirname(os.path.abspath(__file__)), "fetch_events.py")); F = _iu.module_from_spec(_sp); _sp.loader.exec_module(F)
ev = [{"id": str(i), "t": "2026-12-20T1%d:0%d:00Z" % (1 + i // 6, i % 6), "type": "blast", "place": "طهران", "srcs": ["s%d" % (i % 3)]} for i in range(9)]
ev += [{"id": "x", "t": "2026-12-20T20:00:00Z", "type": "blast", "place": "طهران", "srcs": ["s9"]}, {"id": "y", "t": "2026-12-20T11:30:00Z", "type": "naval", "place": "مضيق هرمز", "srcs": ["s1"]}]
m = F.merge_runs(ev)
chk("nine reports of one blast = one pin", len([e for e in m if e["type"] == "blast" and e["t"] < "2026-12-20T14"]) == 1 and set(m[0]["srcs"]) >= {"s0", "s1", "s2"})
chk("a later blast (hours after) is a new pin", any(e["id"] == "x" for e in m))
chk("another kind elsewhere stays", any(e["id"] == "y" for e in m))
chk("drone taken over", K("الحرس الثوري الإيراني: سيطرنا على مسيرة أمريكية من طراز إم كيو إم 170 في أجواء جزيرة قشم") == "intercept"
    and PL("الحرس الثوري الإيراني: سيطرنا على مسيرة أمريكية من طراز إم كيو إم 170 في أجواء جزيرة قشم") == "جزيرة قشم")
chk("khasab / musandam = the strait", PL("الحرس الثوري الإيراني: انفجار ناقلتي نفط مخالفتين إثر اصطدامهما بألغام بحرية شمال خصب وشرق مسندم") == "مضيق هرمز")
chk("ukmto security incident", K("هيئة عمليات التجارة البحرية البريطانية: بلاغ عن حادث أمني شمل سفينة شحن وقوات عسكرية قرب مضيق هرمز") == "naval")
chk("«الحرس الثوري الإيراني: …» is the IRGC's claim (1 Jan)", (E.event("الحرس الثوري الإيراني: حرائق بناقلتي نفط إثر اصطدامهما بألغام شرقي مضيق هرمز وشمال جزيرة أم الغنم العمانية") or {}).get("claim") == "irgc" and (E.event("بحرية الجيش الإيراني: حرائق في ناقلتي نفط مخالفتين إثر اصطدامهما بألغام بحرية شرقي مضيق هرمز فجر اليوم") or {}).get("claim") is None)
chk("«ترمب: لا أعلم شيئا عن التفجيرات التي وقعت في إيران» is a statement (1 Jan)", K("الرئيس الأميركي دونالد ترمب: لا أعلم شيئا عن التفجيرات التي وقعت في إيران، لكن طهران تتصرف بشكل سيئ.") is None and K("انفجار في مدينة شيراز") == "blast")
import fetch_events as F
_b = lambda i, t, ty, pl, la, lo, h: {"id": i, "t": t, "type": ty, "place": pl, "lat": la, "lon": lo, "title": h, "srcs": ["x"]}
_m = F.merge_runs([_b("1", "2026-12-31T23:25:00Z", "boom", "ميناء بندر عباس", 27.18, 56.27, "إعلام إيراني: دوي انفجار جديد في بندر عباس"), _b("2", "2026-12-31T23:44:00Z", "blast", "ميناء بندر عباس", 27.18, 56.27, "مشاهد للحظة الانفجار في بندر عباس"), _b("3", "2026-12-31T23:50:00Z", "boom", "بوشهر", 28.92, 50.83, "دوي انفجار في بوشهر")])
chk("a boom then the blast footage at the same place = one pin; another city stays (1 Jan)", len(_m) == 2 and {e["type"] for e in _m} == {"blast", "boom"})
_m = F.merge_runs([_b("1", "2027-01-01T08:21:00Z", "naval", "مضيق هرمز", 26.57, 56.25, "بحرية الجيش: حرائق في ناقلتي نفط إثر اصطدامهما بألغام شرقي مضيق هرمز"), _b("2", "2027-01-01T10:30:00Z", "naval", "جزيرة أم الغنم (عُمان)", 26.37, 56.37, "الحرس الثوري: حرائق بناقلتي نفط إثر اصطدامهما بألغام شمال جزيرة أم الغنم"), _b("3", "2027-01-01T10:40:00Z", "naval", "جزيرة لارك", 26.85, 56.35, "صاروخ يصيب سفينة شحن قرب جزيرة لارك")])
chk("two reports of one mine incident 25 km apart = one pin; a different ship hit stays (1 Jan)", len(_m) == 2)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts"))
import ir_common as IRC
chk("ticker: Pakistan's «بلوشستان» is not Iran; «سيستان وبلوشستان» and «قم» still are (1 Jan)", not IRC.KEY.search(IRC._nz("الجيش الباكستاني: مقتل 45 مسلحا و23 جنديا في اشتباكين منفصلين في إقليمي بلوشستان وخيبر بختون خوا")) and IRC.KEY.search(IRC._nz("هجوم مسلح في محافظة سيستان وبلوشستان")) and IRC.KEY.search(IRC._nz("انفجار في مدينة قم")) and not IRC.KEY.search(IRC._nz("قمة الدوحة تبحث الأمن الإقليمي")))
chk("a fighter jet hitting a building / a residential area hit with fires is a strike (1 Jan)", K("إعلام إيراني: مقاتلة استهدفت مبنى في شارع طبرسي في مشهد") == "strike" and K("التلفزيون الإيراني: استهداف منطقة سكنية في مدينة مشهد ونشوب حرائق في 3 مبان") == "strike")
chk("«الضربة في مشهد كانت محاولة اغتيال» says what a strike was, not a new one (1 Jan)", K("أكسيوس عن مصدرين: الضربة في مشهد كانت محاولة اغتيال نفذتها إسرائيل ضد قيادي إيراني رفيع") is None and K("غارات جوية تستهدف موقعا قرب أصفهان") == "strike")
_m = F.merge_runs([_b("1", "2027-01-01T22:28:00Z", "blast", "مشهد", 36.3, 59.6, "صورة متداولة للانفجارات في مدينة مشهد"), _b("2", "2027-01-01T22:41:00Z", "strike", "مشهد", 36.3, 59.6, "مقاتلة استهدفت مبنى في مشهد")])
chk("the explosions seen then the strike at the same place = one pin (1 Jan)", len(_m) == 1 and _m[0]["type"] == "strike" and _m[0]["t"].startswith("2027-01-01T22:28"))
_m = F.merge_runs([_b("1", "2027-01-01T22:28:00Z", "strike", "مشهد", 36.3, 59.6, "مقاتلة استهدفت مبنى في مشهد"), _b("2", "2027-01-01T23:12:00Z", "security", "مشهد", 36.3, 59.6, "أكسيوس: إسرائيل حاولت اغتيال المرشد في مشهد"), _b("3", "2027-01-01T23:20:00Z", "security", "تبريز", 38.08, 46.29, "اعتقال خلية في تبريز")])
chk("«حاولت اغتيال… في مشهد» is the Mashhad strike; an arrest elsewhere stays (1 Jan)", len(_m) == 2 and {e["type"] for e in _m} == {"strike", "security"})
chk("«قصف استهدف مطار مهرآباد في طهران» / «لهجوم أميركي» are strikes (1 Jan 2027)", K("إعلام إيراني: قصف استهدف مطار مهرآباد في طهران") == "strike" and K("إعلام إيراني: نقاط في سيستان وبلوشستان تعرضت لهجوم أميركي - إسرائيلي") == "strike")
chk("the Fordow strike in every wording (2 Jan 2027)", all(K(h) == "strike" for h in ("إيران تعلن تعرض منشأة فوردو النووية لهجوم جديد", "فوردو تحت القصف مجددا.. استهداف حصن إيران النووي", "وكالة الطاقة الذرية الإيرانية: ضربات تستهدف مجمع فوردو النووي", "منظمة الطاقة الذرية الإيرانية: منشأة فوردو النووية استهدفت خلال الهجمات الأمريكية والإسرائيلية")) and PL("وكالة الطاقة الذرية الإيرانية: ضربات تستهدف مجمع فوردو النووي") is not None)
if bad: print("FAIL", bad); sys.exit(1)
print("ok")
