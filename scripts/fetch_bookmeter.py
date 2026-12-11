# docs/targets.json のISBNについて読書メーターの登録数・感想数・評価％を取り、data/bookmeter.json に保存する
import json, re, os, time, datetime, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
LIMIT = int(os.environ.get("LIMIT", "0"))
def isbn10(i13):
    b = i13[3:12]; s = sum((10-k)*int(c) for k, c in enumerate(b)); c = (11 - s % 11) % 11
    return b + ("X" if c == 10 else str(c))
def num(pat, h):
    m = re.search(pat, h, re.S); return int(m.group(1)) if m else None
p = ROOT / "data/bookmeter.json"
db = json.load(open(p)) if p.exists() else {}
today = datetime.date.today().isoformat()
targets = [i for i in json.load(open(ROOT / "docs/targets.json")) if len(i) == 13 and i.isdigit() and i.startswith("978")]  # 979はISBN-10にできない
todo = [i for i in targets if db.get(i, {}).get("fetched", "")[:7] != today[:7]]  # 今月まだ取っていないもの
if LIMIT: todo = todo[:LIMIT]
ok = ng = 0
errs = {}
for n, i in enumerate(todo):
    for k in range(3):
        try:
            url = f"https://bookmeter.com/books/{db[i]['id']}" if db.get(i, {}).get("via") == "search" else f"https://bookmeter.com/b/{isbn10(i)}"
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ja-JP"}), timeout=20)
            h = r.read().decode("utf-8", "ignore")
            db[i] = {"id": r.geturl().rsplit("/", 1)[-1], "reg": num(r'bm-details-side__pickup">(\d+)', h),
                     "rev": num(r'感想・レビュー\s*</[^>]+>\s*<[^>]+>\s*(\d+)', h),
                     "pct": num(r'supplement__value average">(\d+)', h), "fetched": today,
                     "asin": (re.search(r"amazon\.co\.jp/dp/([A-Z0-9]{10})", h) or [None, None])[1],
                     **({"via": "search"} if db.get(i, {}).get("via") == "search" else {})}
            ok += 1; break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                db[i] = {"missing": True, "fetched": today, **({"searched": db[i]["searched"]} if db.get(i, {}).get("searched") else {})}; ng += 1; break
            errs[e.code] = errs.get(e.code, 0) + 1
        except Exception as e:
            errs[type(e).__name__] = errs.get(type(e).__name__, 0) + 1
        if k < 2: time.sleep(30)  # 一時的なエラーは30秒待ってやり直す
    else:
        ng += 1
    if n % 50 == 49: json.dump(db, open(p, "w"), ensure_ascii=False, indent=0)
    time.sleep(2.5)
json.dump(db, open(p, "w"), ensure_ascii=False, indent=0)
print("エラーの内訳", errs); print("取得", ok, "失敗・未登録", ng, "残り", len(targets) - len(todo) if LIMIT else 0)
