"""Icon against text, on the real reports that were wrong on the map (owner, 2 Jan 2027), and the guard that runs on every event before it is published."""
import glob, json, os, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PS = [("المدير العام لوزارة الصحة بغزة للجزيرة: الاحتلال استهدف عائلة كاملة بحي التفاح ومركزا لبلدية غزة وخيام نازحين", "hit"),
 ("صفارات إنذار تدوي في تل أبيب", "siren"), ("مصدر في الإسعاف والطوارئ: شهيد بنيران قوات الاحتلال في مخيم جباليا شمالي قطاع غزة", "gun"),
 ("مراسلة الجزيرة: مستوطنون مسلحون يهاجمون أطراف قرية دير قديس غرب رام الله", "settler"),
 ("قالت وسائل إعلام فلسطينية، الخميس، إن الجرافات الإسرائيلية هدمت منزل مواطن في بلدة نحالين غرب بيت لحم بالضفة الغربية المحتلة، بذريعة البناء دون ترخيص.", "demol"),
 ("مراسل الجزيرة: غارة من مسيرة إسرائيلية غربي مخيم النصيرات وسط قطاع غزة", "drn"), ("مراسل الحدث: اعتراض دفعة جديدة من الصواريخ الإيرانية فوق تل أبيب", "int"),
 ("دخول 120 شاحنة مساعدات إلى قطاع غزة عبر معبر كرم أبو سالم", "hum"), ("مراسل الجزيرة: قصف مدفعي إسرائيلي شرقي مدينة غزة", "shl")]
SD = [("مصدر عسكري بالجيش السوداني للجزيرة: قصف فندق بمدينة القضارف وإصابة مدنيين", "hit"), ("نازحون من القضارف ل الحدث: المسيرات والقصف المدفعي كانت تنطلق من إثيوبيا", None),
 ("السودان: مسيرات تضرب فندقا في القضارف وتقتل مصورا صحافيا", "drn")]
if len(sys.argv) > 1:
    c, m, L = {"palestine": ("palestine", "ps_events", PS), "sudan": ("sudan", "sd_events", SD)}[sys.argv[1]]
    sys.path[:0] = [os.path.join(ROOT, "countries", c, "scripts"), os.path.join(ROOT, "scripts")]
    E = __import__(m); import icon_check as I
    bad = [(t[:60], E.kind(t), k) for t, k in L if E.kind(t) != k or (k and I.why(k, t))]
    print("FAIL" if bad else "ok", sys.argv[1], bad or ""); sys.exit(bool(bad))
bad = [c for c in ("palestine", "sudan") if subprocess.run([sys.executable, "-B", os.path.abspath(__file__), c]).returncode]
sys.path.insert(0, os.path.join(ROOT, "scripts")); import icon_check as I
ev = [{"type": "hum", "title": PS[0][0]}, {"type": "int", "title": PS[1][0]}, {"type": "shl", "title": PS[2][0]}, {"type": "siren", "title": PS[1][0]}]
n = I.apply(ev)
if n != 3 or [e.get("ic") for e in ev[:3]] != ["hit", "siren", "gun"] or "ic" in ev[3] or len(ev) != 4: bad.append("the guard let a wrong icon through, corrected it wrongly, or dropped an event")
for t, k in PS:
    if k != "hum" and I.read(t) != k: bad.append("the correction reads %s, not %s: %s" % (I.read(t), k, t[:50]))
ev[0]["type"] = "hit"; I.apply(ev)
if "ic" in ev[0]: bad.append("a corrected event keeps the neutral mark")
for f in ["scripts"] + ["countries/%s/scripts" % c for c in ("lebanon", "iran", "iraq", "sudan", "palestine")]:
    if "icon_check.apply(" not in open(os.path.join(ROOT, f, "fetch_events.py"), encoding="utf-8").read(): bad.append(f + ": the event feed does not pass the icon guard")
    if 'e.get("ic")' not in open(os.path.join(ROOT, f, "audit_map.py"), encoding="utf-8").read(): bad.append(f + ": the audit does not report it")
for p in glob.glob(os.path.join(ROOT, "countries", "*", "index.html")):
    if "if(e.ic&&EVK[e.ic])return e.ic" not in open(p, encoding="utf-8").read(): bad.append(p + ": the page ignores the guard")
print("FAIL" if bad else "ok", bad or ""); sys.exit(bool(bad))
