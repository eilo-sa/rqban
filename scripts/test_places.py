"""places unit: homonym disambiguation, curated priority, research queue, OCHA column detection, gazetteer resume."""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["RQ_OFFLINE"] = "1"
tmp = tempfile.mkdtemp(); os.chdir(tmp)
import fetch_events as fe, placeq
ok = 0; bad = 0
def check(c, msg):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("FAIL", msg)

# a fake index: the same village name in Taiz and in Hajjah, another in two Taiz districts
fe._GI = {
  "الحصن": [("الحصن", 13.45, 43.95, "تعز", "المسراخ", "geo", None), ("الحصن", 15.70, 43.40, "حجة", "عبس", "geo", None)],
  "المدرجة": [("المدرجة", 13.30, 43.70, "تعز", "الوازعية", "ocha", None), ("المدرجة", 13.65, 44.20, "تعز", "التعزية", "ocha", None)],
  "الشقيرة": [("الشقيرة", 13.50, 44.10, "تعز", "", "geo", None), ("الشقيرة", 13.52, 44.12, "تعز", "صبر الموادم", "curated", 3), ("الشقيرة", 15.0, 44.0, "صنعاء", "", "geo", None)],
}
pk = lambda n, text, ctx: fe.pick_place(n, fe._GI[n], text, ctx)
# 1 governorate named -> the right twin
r = pk("الحصن", "قصف على قرية الحصن في تعز", {"تعز"}); check(r and r[3] == "تعز" and abs(r[1] - 13.45) < .01, "gov picks Taiz twin")
r = pk("الحصن", "قصف على قرية الحصن بحجة", {"حجة"}); check(r and r[3] == "حجة", "gov picks Hajjah twin")
# 2 no clue -> never guess, queued as ambiguous
placeq._BUF.clear()
r = pk("الحصن", "قصف على قرية الحصن", set()); check(r is None, "no clue -> no pin")
check(placeq._BUF.get("الحصن", {}).get("reason") == "ambiguous", "queued as ambiguous")
# 3 same governorate, far apart, no district -> ambiguous
r = pk("المدرجة", "اشتباكات في المدرجة بتعز", {"تعز"}); check(r is None, "two Taiz twins, no district -> no pin")
# 4 curated wins over the gazetteer
r = pk("الشقيرة", "قصف الشقيرة", set()); check(r and r[4] == 3 and abs(r[1] - 13.52) < .01, "curated entry preferred, ring kept")
# 5 district clue (district index faked)
import re
fe._DI = {re.sub(r"^ال", "", fe.norm(n)): [(n, la, lo, "تعز")] for n, la, lo in (("الوازعية", 13.3, 43.6), ("التعزية", 13.66, 44.2))}
r = pk("المدرجة", "اشتباكات في المدرجة بمديرية الوازعية في تعز", {"تعز"}); check(r and abs(r[2] - 43.70) < .01, "district names the twin")
# 6 queue: names_in, distinct-report counting, resolve
placeq._BUF.clear()
check("جبل الأفحام" in placeq.names_in("قصف حوثي على جبل الأفحام شرق المدينة"), "names_in finds جبل الأفحام")
placeq.note("جبل الأفحام", "unresolved", "نص 1", ["تعز"]); placeq.flush(now=100)
placeq.note("جبل الأفحام", "unresolved", "نص 1", ["تعز"]); placeq.flush(now=200)
placeq.note("جبل الأفحام", "unresolved", "نص 2", ["تعز"]); placeq.flush(now=300)
q = json.load(open("places_queue.json", encoding="utf-8"))
check(q["جبل الأفحام"]["count"] == 2, "counts distinct reports, not runs (%s)" % q["جبل الأفحام"]["count"])
placeq.resolved("جبل الأفحام", "curated"); placeq.flush(now=400)
q = json.load(open("places_queue.json", encoding="utf-8")); check(q["جبل الأفحام"]["status"] == "resolved", "resolved closes it")
s = placeq.summary(); check(s.get("resolved") == 1, "summary counts")
# 7 curated file is valid and every entry has the required fields
d = json.load(open(os.path.join(os.path.dirname(fe.__file__), "places_ye.json"), encoding="utf-8"))
for p in d["places"]:
    check(all(k in p for k in ("name", "lat", "lon", "conf", "sources")) and p["conf"] in ("verified", "probable", "inferred"), "curated entry fields: %s" % p.get("name"))
    check(p["conf"] != "verified" or len(p["sources"]) >= 2, "verified needs 2 independent sources: %s" % p.get("name"))
    check(12 < p["lat"] < 19 and 41 < p["lon"] < 55, "inside Yemen: %s" % p.get("name"))
# 8 OCHA column detection
import fetch_ocha as fo
cols = fo.columns([{"Latitude": "13.5", "Longitude": "44.0", "PPL_NAME_AR": "قرية", "ADM1_AR": "تعز", "ADM2_AR": "المسراخ"}])
check(cols[:3] == ("Latitude", "Longitude", "PPL_NAME_AR"), "ocha columns %s" % (cols,))
# 9 weekly places section
sys.path.insert(0, os.path.join(os.path.dirname(fe.__file__), "..", "server"))
import daily_report as D
L = D.places_section({"yemen": {"جبل X": {"status": "pending", "reason": "unresolved", "count": 3, "last": 150, "govs": ["تعز"]}}}, 100, 200)
check(any("جبل X" in l for l in L), "weekly section lists pending names")
# 10 a single common word that is also a village name is a place only after a place cue (live regression 14 Dec:
#    'مستشفى' -> village «المستشفى» 40 km off, 'ضربة' -> «الضربة», a Riyadh attack -> «التحالف» in Hadramawt)
import re as _re
fe._GI = {}
def _add(n, la, lo, g, src="ocha"): fe._GI.setdefault(_re.sub(r"^ال", "", fe.norm(n)), []).append((n, la, lo, g, "", src, None))
for w, la, lo, g in [("المستشفى", 13.39, 44.29, "تعز"), ("الضربة", 13.6, 44.0, "تعز"), ("التحالف", 15.9, 49.0, "حضرموت"), ("كحلان", 13.47, 44.08, "تعز"), ("الحصن", 13.45, 43.95, "تعز")]: _add(w, la, lo, g)
gp = lambda t, ctx: [x[0] for x in fe.geo_places(t, [], ctx)]
check(gp("قصف حوثي على مستشفى الثورة العام في تعز", {"تعز"}) == [], "'مستشفى' is not the village «المستشفى»")
check(gp("أكثر من 40 ضربة جوية تستهدف تحشيدات الحوثي بتعز", {"تعز"}) == [], "'ضربة' is not the village «الضربة»")
check(gp("التحالف: إحباط محاولة اعتداء على أحد الأعيان المدنية في الرياض بمسيرة", set()) == [], "'التحالف' is not a place")
check(any("كحلان" in g for g in gp("إحباط هجومين حوثيين على مواقع الجيش في قرية كحلان", {"تعز"})), "'قرية كحلان' is placed")
check(any("الحصن" in g for g in gp("قصف على منطقة الحصن في تعز", {"تعز"})), "'منطقة الحصن' is placed")
# 11 a named facility must match on a whole distinctive word ('الثورة'), not on 'اليمني' hidden inside 'اليمنية' (live 14 Dec)
fe._POI[:] = [(fe.norm("المستشفى اليمني السويدي"), "المستشفى اليمني السويدي", 13.576, 44.023, "تعز"), (fe.norm("هيئة مستشفى الثورة العام - محافظة تعز"), "هيئة مستشفى الثورة العام - محافظة تعز", 13.588, 44.018, "تعز")]
r = fe.poi_refine("القوات الحكومية اليمنية: مليشيا الحوثي قصفت مستشفى الثورة العام في مدينة تعز", 13.58, 44.02, 2, {"تعز"})
check(r and "الثورة" in r[0], "Al-Thawra hospital, not the Yemeni-Swedish one: %s" % (r,))
r = fe.poi_refine("قصف حوثي يستهدف المستشفى اليمني السويدي في تعز", 13.58, 44.02, 2, {"تعز"})
check(r and "السويدي" in r[0], "the Yemeni-Swedish hospital when the text names it")
_saved_di, _saved_gi = fe._DI, fe._GI; fe._DI = None; fe._GI = {}
r = fe.locate("وسائل إعلام تابعة لأنصار الله الحوثيين: هجوم يستهدف مفرق المخا بمديرية موزع في تعز", "clash")
check(r and r[0].startswith("موزع"), "a junction named after Mokha in Mawza district is in Mawza, not Mokha town: %s" % (r,))
fe._DI, fe._GI = _saved_di, _saved_gi
_saved_di, _saved_gi = fe._DI, fe._GI; fe._DI = None; fe._GI = {}
r = fe.locate("غارات تستهدف مواقع حوثية بمأرب.. وفك حصار تعز أولوية", "air")
check(r and "تعز" not in r[6] and fe.gov_of(*fe.finalize("t1", r)) == "مأرب", "a headline's second clause ('.. وفك حصار تعز') does not pull a Marib strike into Taiz: %s" % (r,))
fe._DI, fe._GI = _saved_di, _saved_gi
r = fe.locate("اشتباكات على الجبهة الغربية لتعز.. ودخول المسيرات", "clash")
check(r and r[0] == "مدينة تعز" and abs(r[1] - 13.58) < .1 and abs(r[2] - 43.97) < .1, "'الجبهة الغربية لتعز' is the city's western front: %s" % (r,))
r = fe.locate("مصادر الحدث: ضربات جوية تستهدف منطقة رأس عيسى شمال مدينة الحديدة", "air")
check(r and r[6] == ["الحديدة"], "Ras Isa carries its governorate even when the port point is off the boundary file: %s" % (r,))
r = fe.locate("مراسل الحدث: قصف حوثي متواصل على الأحياء الغربية لتعز", "clash")
check(r and r[0] == "مدينة تعز" and abs(r[2] - 43.97) < .1, "'الأحياء الغربية لتعز' are the city's western neighbourhoods: %s" % (r,))
# 12 a governorate / capital name in the text ('مصادر من صنعاء') is not the distinctive word that identifies a facility (live 19 Dec)
_sp = list(fe._POI); fe._POI[:] = [(fe.norm("مدرسة صنعاء لتعليم قيادة السيارات"), "مدرسة صنعاء لتعليم قيادة السيارات", 15.27812, 44.24571, "أمانة العاصمة")]
r = fe.poi_refine("مصادر من صنعاء: غارات عنيفة تستهدف أنفاقا ومخازن وقود ومركز قيادة للأمن الوقائي الحوثي", 15.33, 44.2, 1, {"أمانة العاصمة", "صنعاء"})
check(r is None, "'مركز قيادة' in a Sanaa story is not the Sanaa driving school: %s" % (r,))
fe._POI[:] = _sp
# 13 a roundup naming several governorates as separate places ('بصنعاء والحديدة وحصار تعز') stays on the first one, not on a point averaged between them
_saved_di, _saved_gi = fe._DI, fe._GI; fe._DI = None; fe._GI = {}
r = fe.locate("غارات تستهدف مواقع حوثية بصنعاء والحديدة وحصار تعز يتصاعد", "air")
check(r and r[0] == "صنعاء" and fe.gov_of(r[1], r[2]) in ("صنعاء", "أمانة العاصمة"), "a Sanaa+Hodeidah roundup is placed in Sanaa, not in rural Hodeidah: %s" % (r,))
r = fe.locate("القوات الحكومية: غارات على مواقع الحوثيين في جبهات محافظتي مأرب والجوف", "air")
check(r and r[0] == "مأرب" and r[1] > 15.8, "the Marib-Jawf fronts still sit on their shared front: %s" % (r,))
fe._DI, fe._GI = _saved_di, _saved_gi
# 14 a spot tied to a front of Taiz city ('منطقة عراعر بالجبهة الشمالية لمدينة تعز') is not a same-named village 70 km west (live 19 Dec)
_saved_di, _saved_gi = fe._DI, fe._GI; fe._DI = None; fe._GI = {}; _add("العراعر", 13.5299, 43.3766, "تعز", "osm")
r = fe.locate("القوات الحكومية اليمنية: الطيران الحربي يستهدف موقع لجماعة الحوثي في منطقة عراعر بالجبهة الشمالية لمدينة تعز", "air")
check(r and fe.km_between(r[1], r[2], 13.5789, 44.0178) < 12, "Arar on the city's northern front, not the far western homonym: %s" % (r,))
fe._DI, fe._GI = _saved_di, _saved_gi
# 15 'منطقة العروس بتعز' is Al-Arous, the summit of Jabal Saber, not the generic city outskirts (live 19 Dec)
r = fe.locate("القوات المسلحة اليمنية: قتيلان و8 مصابين مدنيين جراء استهداف حوثي لمنطقة العروس بتعز", "clash")
check(r and r[0].startswith("العروس") and abs(r[1] - 13.5257) < .01, "Al-Arous on Jabal Saber: %s" % (r,))
# 16 'جبهات ومحاور' (front axes) is never the village «المحاور», even from an index cached before the word joined STOP (live 19 Dec)
_saved_di, _saved_gi = fe._DI, fe._GI; fe._DI = None; fe._GI = {}; _add("المحاور", 13.2022, 44.021, "تعز", "osm")
r = fe.locate("تتواصل المواجهات العسكرية في محافظة تعز، مع دخول الهجوم الحوثي على عدة جبهات ومحاور يومه التاسع.", "clash")
check(r and "المحاور" not in r[0], "'ومحاور' is not the village المحاور: %s" % (r,))
fe._DI, fe._GI = _saved_di, _saved_gi
# 17 a compound bearing ('الجبهة الشمالية الغربية', also typed 'الشمالة الغربية') puts the spot north-west of Taiz city
r = fe.locate("للقوات الحكومية اليمنية: أحبطنا محاولة تسلل للحوثيين في الجبهة الشمالة الغربية لمدينة تعز", "clash")
check(r and r[0] == "مدينة تعز" and r[1] > 13.59 and r[2] < 44.0, "the north-western front of Taiz city: %s" % (r,))
# 18 a named front with a bearing of Taiz ('جبهة الدفاع الجوي غربي تعز') is the city's west front, not the governorate's far west coast
r = fe.locate("القوات الحكومية اليمنية: قواتنا صدت خلال الليل 3 هجمات متتالية للحوثيين على جبهة الدفاع الجوي غربي تعز", "clash")
check(r and r[0] == "مدينة تعز" and r[2] < 44.0 and abs(r[2] - 44.0178) < .1, "named front west of Taiz -> west of the city: %s" % (r,))
r = fe.locate("معارك في جبهة مقبنة غربي تعز", "clash")
check(r and r[0].startswith("مقبنة"), "a named district front keeps its district: %s" % (r,))
r = fe.locate("هجوم على جبهة الدفاع الجوي غربي محافظة تعز", "clash")
check(r and r[0] != "مدينة تعز", "'غربي محافظة تعز' is the governorate, not the city: %s" % (r,))
_add("بني الحارث", 15.445, 44.22, "أمانة العاصمة")
# 19 a missile launched from A that FELL in B sits at B (the impact), with the launch point drawn from A
r, lp, ln = fe.resolve("القوات المسلحة اليمنية: ميليشيا الحوثي أطلقت صاروخا من ذمار وسقط في بني الحارث بصنعاء", "drone")
check(r and r[0].startswith("بني الحارث") and lp and "ذمار" in ln, "launched from Dhamar, fell in Bani al-Harith -> Bani al-Harith with a launch point: %s %s %s" % (r, lp, ln))
# 20 'جبهات القتال شمالي وغربي تعز' (two bearings joined by و) are the city's north-west fronts
r = fe.locate("القوات الحكومية اليمنية: نخوض مواجهات عنيفة مع جماعة الحوثي في عدد من جبهات القتال شمالي وغربي تعز", "clash")
check(r and r[0] == "مدينة تعز" and r[1] > 13.58 and r[2] < 44.0178, "fronts north and west of Taiz -> north-west of the city: %s" % (r,))
# 21 'مصادر من تعز: غارات… شمال غربي مدينة تعز': the bearing is the city phrase's, not the source's 'تعز'
r = fe.locate("مصادر من تعز: غارات تستهدف مواقع الحوثيين شمال غربي مدينة تعز", "air")
check(r and r[0] == "مدينة تعز" and r[1] > 13.58 and r[2] < 44.0178, "strikes north-west of Taiz city after a 'from Taiz' source -> north-west: %s" % (r,))
# 22 'الحوثي تشن قصفا مدفعيا من مناطق تمركزها بجبل صبر باتجاه أحياء تعز': the shells land in the city (the gun position is context)
r = fe.locate("مصادر الحدث: ميليشيات الحوثي تشن قصفا مدفعيا من مناطق تمركزها بجبل صبر باتجاه أحياء تعز", "clash")
check(r and "تعز" in r[0] and r[0] != "جبل صبر" and r[5] != "hou", "Houthi shelling from Sabr toward Taiz districts -> the city, not the gun position nor Houthi ground: %s" % (r,))
# 25 Dec: «جبل صبرة جنوب تعز» is a spelling of Jabal Sabr, not al-Sabra district (13.72, 44.41)
_add("الصبرة", 13.7208, 44.4084, "إب")
r = fe.locate("مراسل الحدث: سلسلة غارات على مواقع وتحشيدات في جبل صبرة جنوب تعز", "air"); check(r and r[0] == "جبل صبر", "'جبل صبرة' -> Jabal Sabr, got %r" % (r,))
# 25 Dec: 'ضربات… معسكرات حوثية في محيط مدينة عمران' names the (Houthi-held) city: not the pooled Houthi ground of the governorate
r = fe.locate("مراسل الحدث: عدة ضربات تستهدف معسكرات حوثية في محيط مدينة عمران شمال اليمن", "air"); check(r and abs(r[1] - 15.659) < .02 and abs(r[2] - 43.944) < .02, "'محيط مدينة عمران' -> Amran city, got %r" % (r,))
# 26 Dec: 'اشتداد المعارك في مشرعة وحدنان عقب سيطرة الحوثيين على صبر الموادم': the fighting is in Mashraa, the takeover is background
_add("مشرعة وحدنان", 13.53, 44.01, "تعز")
_add("مشرعة وحدنان", 15.10, 44.20, "صنعاء")   # a homonym elsewhere: the cut text alone cannot pick one, the governorate of the whole text does
r = fe.resolve("مراسل الحدث: اشتداد المعارك في مشرعة وحدنان عقب سيطرة الحوثيين على صبر الموادم", "clash")[0]; check(r and "مشرعة" in r[0] and abs(r[1] - 13.53) < .05, "fighting placed on Mashraa (Taiz), not the background takeover: %r" % (r,))
r = fe.resolve("سيطرة الحوثيين على صبر الموادم", "clash")[0]; check(r and "صبر الموادم" in r[0], "the takeover alone stays on Sabr al-Mawadim: %r" % (r,))
# 26 Dec: 'العاصمة اليمنية صنعاء' / 'مصادر من صنعاء: … في أنحاء متفرقة من المدينة' are the capital, not pooled Houthi ground of the governorate
for _t, _k in [("وسائل إعلام تابعة لأنصار الله الحوثيين: غارات تستهدف القصر الجمهوري ومواقع أخرى في العاصمة اليمنية صنعاء", "air"), ("مصادر من صنعاء: 8 مسيرات انقضاضية استهدفت الليلة مواقع حوثية في أنحاء متفرقة من المدينة", "drone")]:
    r = fe.resolve(_t, _k)[0]; check(r and abs(r[2] - 44.207) < .03, "capital Sanaa, got %r" % (r,))
_th = [p for p in d["places"] if p.get("name") == "ثعبات"]
check(len(_th) == 1 and abs(_th[0]["lat"] - 13.5615) < .01 and abs(_th[0]["lon"] - 44.0296) < .01 and _th[0]["gov"] == "تعز" and _th[0].get("sources"), "2 Jan 2027: Tha'bat (east Taiz front, OSM 13.5615, 44.0296) is a curated place with its source")
print("places tests: %d ok, %d failed" % (ok, bad)); sys.exit(1 if bad else 0)
