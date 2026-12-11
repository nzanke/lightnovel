# 小説家になろうの「書報」（出版作品紹介）を新しい順に読み、なろう発の本を data/narou.json に保存する
# ISBN-13 は書影（楽天ブックス）の URL から取る。ISBN がない本（電子書籍の書影など）は発売月と書名で残す
# サイトは2025年1月以降の本だけ扱うので、2024年12月より前の本だけのページまで来たら止める
import json, re, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (lightnovel-chumoku; +https://nzanke.github.io/lightnovel/)"
STOP = "2024-12"
LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else 0  # 試し用：読むページ数の上限
def get(u):
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30).read().decode("utf-8", "ignore")
        except Exception:
            if k == 2: raise
            time.sleep(5)
isbns, notes, page = set(), set(), 1
while True:
    h = get(f"https://syosetu.com/syuppan/list/?p={page}")
    cards = h.split('class="c-card p-syuppan-list"')[1:]
    if not cards: break
    months = []
    for c in cards:
        t = re.search(r'class="p-syuppan-list__title"[^>]*>([^<]+)<', c)
        d = re.search(r"発売日</span>\s*(\d{4})年(\d{1,2})月", c)
        m = f"{d.group(1)}-{int(d.group(2)):02d}" if d else ""
        months.append(m)
        i = re.search(r'data-original="[^"]*?/(97[89]\d{10})[_.]', c)
        if i: isbns.add(i.group(1))
        elif t and m: notes.add((m, t.group(1).strip()))
    print(page, len(cards), "冊", min(x for x in months if x) if any(months) else "", "ISBN計", len(isbns))
    if all(x and x < STOP for x in months): break
    if LIMIT and page >= LIMIT: break
    page += 1; time.sleep(1)
p = ROOT / "data/narou.json"
old = json.load(open(p)) if p.exists() else {"isbn": [], "title": []}
if not LIMIT and len(isbns) < max(1000, len(old["isbn"]) * 0.9): raise SystemExit(f"{len(isbns)}件しか取れませんでした（前回 {len(old['isbn'])} 件）")
isbns |= set(old["isbn"]); notes |= {tuple(x) for x in old["title"]}  # 一度なろう発とわかった本は残す
json.dump({"isbn": sorted(isbns), "title": sorted(notes)}, open(p, "w"), ensure_ascii=False, indent=0)
print("なろう発（ISBNあり）", len(isbns), "／ ISBNなし", len(notes))
