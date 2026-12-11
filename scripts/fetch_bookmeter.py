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
for n, i in enumerate(todo):
    try:
        r = urllib.request.urlopen(urllib.request.Request(f"https://bookmeter.com/b/{isbn10(i)}", headers={"User-Agent": UA, "Accept-Language": "ja-JP"}), timeout=20)
        h = r.read().decode("utf-8", "ignore")
        db[i] = {"id": r.geturl().rsplit("/", 1)[-1], "reg": num(r'bm-details-side__pickup">(\d+)', h),
                 "rev": num(r'感想・レビュー\s*</[^>]+>\s*<[^>]+>\s*(\d+)', h),
                 "pct": num(r'supplement__value average">(\d+)', h), "fetched": today}
        ok += 1
    except urllib.error.HTTPError as e:
        if e.code == 404: db[i] = {"missing": True, "fetched": today}
        ng += 1
    except Exception:
        ng += 1
    if n % 50 == 49: json.dump(db, open(p, "w"), ensure_ascii=False, indent=0)
    time.sleep(1.5)
json.dump(db, open(p, "w"), ensure_ascii=False, indent=0)
print("取得", ok, "失敗・未登録", ng, "残り", len(targets) - len(todo) if LIMIT else 0)
