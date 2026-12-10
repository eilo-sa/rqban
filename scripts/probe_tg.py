import re,urllib.request,sys
H=sys.argv[1:]
for h in H:
    try:
        r=urllib.request.urlopen(urllib.request.Request(f"https://t.me/s/{h}",headers={"User-Agent":"Mozilla/5.0"}),timeout=20).read().decode('utf8','ignore')
        t=re.search(r'<meta property="og:title" content="([^"]*)"',r);ts=re.findall(r'datetime="([^"]+)"',r);tx=re.findall(r'tgme_widget_message_text[^>]*>(.*?)</div>',r,re.S)
        last=re.sub('<[^>]+>','',tx[-1])[:90] if tx else ''
        print(f"{h} | {t.group(1) if t else '-'} | n={len(ts)} | last={ts[-1] if ts else '-'} | {last}")
    except Exception as e: print(h,"ERR",e)
