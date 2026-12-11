import json, re, urllib.request
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
def get(u, accept="text/html"):
    r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA,"Accept":accept,"Accept-Language":"ja-JP","X-Requested-With":"XMLHttpRequest"}),timeout=20)
    return r.status, r.read().decode("utf-8","ignore")
out={}
for i in ["9784049150698","9784094532190"]:
    for name,u,acc in [("partial",f"https://bookmeter.com/search?author=&keyword={i}&partial=true&sort=recommended&type=japanese_v2&page=1","application/json"),
                       ("search",f"https://bookmeter.com/search?keyword={i}","text/html")]:
        try: c,h=get(u,acc); out[f"{i}_{name}"]={"code":c,"len":len(h),"head":h[:1500],"books":sorted(set(re.findall(r'/books/(\d+)',h)))[:5]}
        except Exception as e: out[f"{i}_{name}"]=str(e)[:100]
try:
    c,h=get("https://bookmeter.com/books/22337381")
    t=re.sub(r"<script.*?</script>|<style.*?</style>","",h,flags=re.S)
    t=re.sub(r"<[^>]+>"," ",t); t=re.sub(r"\s+"," ",t)
    out["book"]={"code":c,"len":len(h),"text":t[:3000],"dl":re.findall(r'<dt[^>]*>([^<]*)</dt>\s*<dd[^>]*>(.*?)</dd>',h)[:20]}
except Exception as e: out["book"]=str(e)[:100]
json.dump(out,open("probe/result.json","w"),ensure_ascii=False,indent=1)
