# ラノベニュースオンラインアワードの結果記事を読み取り、data/ln_award.json に保存する
#   python fetch_lnaward.py          … 新しい結果記事だけを探す（毎日）
#   python fetch_lnaward.py backfill … 2025年1月刊までの結果記事を集める（1回だけ）
import json, re, sys, time, html, urllib.request, urllib.parse
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
P = ROOT / "data/ln_award.json"
UA = "Mozilla/5.0 (lightnovel-chumoku; +https://nzanke.github.io/lightnovel/)"
PAT = re.compile(r"ラノベニュースオンラインアワード(\d{4})年(\d{1,2})月刊の投票アンケート結果を発表")
def get(u):
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30).read().decode("utf-8", "ignore")
        except Exception:
            if k == 2: raise
            time.sleep(5)
def text(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()

def parse(aid):
    h = get(f"https://ln-news.com/articles/{aid}")
    m = PAT.search(h)
    if not m: return None, h
    body = h[h.find('class="mce-content-body"'):]
    body = body[:body.find("</div>")]
    division, awards = None, []
    for p in re.findall(r'<p class="mce-center">([\s\S]*?)</p>', body):
        t = text(p)
        if not t or re.fullmatch(r"\d{4}年\d{1,2}月刊", t): continue
        if t.endswith("部門"): division = t; continue
        mm = re.fullmatch(r"(.+?)（([^（）]+)）", t)
        if division and mm: awards.append({"division": division, "title": mm.group(1), "label": mm.group(2)})
    return {"month": f"{m.group(1)}-{int(m.group(2)):02d}", "awards": awards}, h

db = json.load(open(P)) if P.exists() else {}
def add(aid):
    if aid in db: return None
    r, h = parse(aid)
    if r:
        db[aid] = r; print(aid, r["month"], len(r["awards"]), "件")
    time.sleep(1.5)
    return h

# 「アワード結果」のタグの記事一覧（検索窓口）を新しい順に読み、2025年1月刊まで（または保存済みの記事まで）たどる
backfill = len(sys.argv) > 1 and sys.argv[1] == "backfill"
q = urllib.parse.urlencode({"tags": "アワード結果"})
data = json.loads(get(f"https://ln-news.com/articles/search?{q}"))
done = False
while not done:
    for a in data.get("articles", []):
        mm = PAT.search(a["title"])
        if not mm: continue
        ym = f"{mm.group(1)}-{int(mm.group(2)):02d}"
        if ym < "2025-01": done = True; break
        aid = a["path"].rsplit("/", 1)[-1]
        if aid in db and not backfill: done = True; break  # 毎日の確認：保存済みの記事まで来たら終わり
        add(aid)
    if done or not data.get("cursor"): break
    data = json.loads(get(f"https://ln-news.com/articles/search/cursor?{urllib.parse.urlencode({'cursor': data['cursor'], 'tags': 'アワード結果'})}"))
    time.sleep(1)
json.dump(db, open(P, "w"), ensure_ascii=False, indent=0)
print("保存した結果記事", len(db), "（", ", ".join(sorted(v["month"] for v in db.values())), "）")
