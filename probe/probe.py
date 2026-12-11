import json, re, sys, time, urllib.request
from playwright.sync_api import sync_playwright
ISBNS = ["9784049150698","9784049157895","9784040757292","9784815621827","9784094532190"]
def isbn10(i13):
    b=i13[3:12]; s=sum((10-k)*int(c) for k,c in enumerate(b)); c=(11-s%11)%11
    return b+("X" if c==10 else str(c))
out={"amazon_req":[],"amazon_pw":[],"bookmeter":[]}
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
for i in ISBNS:
    u=f"https://www.amazon.co.jp/dp/{isbn10(i)}"
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA,"Accept-Language":"ja-JP"}),timeout=20)
        h=r.read().decode("utf-8","ignore"); code=r.status
    except Exception as e:
        h=""; code=str(e)[:80]
    out["amazon_req"].append({"isbn":i,"code":code,"len":len(h),"captcha":"captcha" in h.lower(),
      "rating":re.findall(r'a-icon-alt">([^<]+)',h)[:2],"count":re.findall(r'acrCustomerReviewText"[^>]*>([^<]+)',h)[:1]})
    time.sleep(2)
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(locale="ja-JP",user_agent=UA)
    pg=ctx.new_page()
    for i in ISBNS[:3]:
        try:
            pg.goto(f"https://www.amazon.co.jp/dp/{isbn10(i)}",timeout=30000); pg.wait_for_timeout(2000)
            h=pg.content()
            out["amazon_pw"].append({"isbn":i,"title":pg.title()[:80],"len":len(h),"captcha":"captcha" in h.lower(),
              "rating":re.findall(r'a-icon-alt">([^<]+)',h)[:2],"count":re.findall(r'acrCustomerReviewText"[^>]*>([^<]+)',h)[:1]})
        except Exception as e: out["amazon_pw"].append({"isbn":i,"err":str(e)[:100]})
    reqs=[]
    pg.on("request",lambda r: reqs.append(r.url) if "bookmeter.com" in r.url and ("api" in r.url or "json" in r.url or "search" in r.url) else None)
    for i in ISBNS[:3]:
        try:
            pg.goto(f"https://bookmeter.com/search?keyword={i}",timeout=30000); pg.wait_for_timeout(4000)
            links=pg.eval_on_selector_all("a[href*='/books/']","els=>els.map(e=>e.getAttribute('href'))")
            rec={"isbn":i,"title":pg.title()[:80],"links":links[:5]}
            if links:
                pg.goto("https://bookmeter.com"+links[0],timeout=30000); pg.wait_for_timeout(3000)
                t=pg.inner_text("body"); rec["book_text"]=re.sub(r"\s+"," ",t)[:1500]
            out["bookmeter"].append(rec)
        except Exception as e: out["bookmeter"].append({"isbn":i,"err":str(e)[:100]})
    out["bm_requests"]=reqs[:30]
    b.close()
json.dump(out,open("probe/result.json","w"),ensure_ascii=False,indent=1)
