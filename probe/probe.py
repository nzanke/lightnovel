import json, re, urllib.request
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
def isbn10(i13):
    b=i13[3:12]; s=sum((10-k)*int(c) for k,c in enumerate(b)); c=(11-s%11)%11
    return b+("X" if c==10 else str(c))
out=[]
for i in ["9784049150698","9784094532190","9784040757292"]:
    for u in [f"https://bookmeter.com/b/{isbn10(i)}", f"https://bookmeter.com/b/{i}"]:
        try:
            r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA,"Accept-Language":"ja-JP"}),timeout=20)
            h=r.read().decode("utf-8","ignore")
            out.append({"u":u,"final":r.geturl(),"code":r.status,"reg":re.findall(r'bm-details-side__pickup">(\d+)',h)[:1],
              "rev":re.findall(r'感想・レビュー\s*</[^>]+>\s*<[^>]+>\s*(\d+)',h)[:2],"pct":re.findall(r'(\d+)\s*</span>\s*<span[^>]*>\s*％',h)[:2],
              "pctctx":[h[m.start()-200:m.start()+30] for m in re.finditer('％',h)][:2]})
        except Exception as e: out.append({"u":u,"err":str(e)[:100]})
json.dump(out,open("probe/result.json","w"),ensure_ascii=False,indent=1)
