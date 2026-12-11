# タイトルから巻数が読めない本について、国立国会図書館サーチの巻次（dcndl:volume）をISBNで引き、data/volumes.json に保存する
import json, re, os, time, urllib.request, urllib.parse, unicodedata, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build import parse_title, MONTHS_ALL
LIMIT = int(os.environ.get("LIMIT", "0"))
books = json.load(open(ROOT / "data/books.json"))
p = ROOT / "data/volumes.json"; db = json.load(open(p)) if p.exists() else {}
todo = []
for b in books:
    if not b["isbn"] or b["isbn"] in db or b["label"] == "コミック化": continue
    if MONTHS_ALL and not any(b["date"].startswith(m) for m in MONTHS_ALL): continue
    _, v, numbered = parse_title(b["title"])
    if not numbered: todo.append(b["isbn"])
if LIMIT: todo = todo[:LIMIT]
print("対象", len(todo))
ok = 0
for n, i in enumerate(todo):
    u = "https://ndlsearch.ndl.go.jp/api/opensearch?" + urllib.parse.urlencode({"isbn": i, "cnt": 1})
    for k in range(3):
        try:
            h = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "lightnovel-chumoku (+https://nzanke.github.io/lightnovel/)"}), timeout=30).read().decode()
            hit = int((re.search(r"<openSearch:totalResults>(\d+)", h) or [0, 0])[1])
            vols = re.findall(r"<dcndl:volume>([^<]*)", h)
            db[i] = {"vol": vols[0] if vols else None, "hit": hit}
            if vols: ok += 1
            print(i, hit, vols[:1]); break
        except Exception as e:
            print(i, "エラー", e); time.sleep(20)
    time.sleep(1.5)
    if n % 40 == 39: json.dump(db, open(p, "w"), ensure_ascii=False, indent=0)
json.dump(db, open(p, "w"), ensure_ascii=False, indent=0)
print("巻次あり", ok, "/", len(todo))
