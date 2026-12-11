# カクヨムの「書籍化作品（小説）」の一覧を新しい順に読み、ISBN-13 を data/kakuyomu.json に保存する
# 一覧は2024年7月ごろより前の本が ISBN ではない番号で並ぶので、ISBN のリンクがなくなったページで止める（サイトは2025年1月以降の本だけ扱う）
import json, re, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (lightnovel-chumoku; +https://nzanke.github.io/lightnovel/)"
def get(u):
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30).read().decode("utf-8", "ignore")
        except Exception:
            if k == 2: raise
            time.sleep(5)
isbns, page, total = set(), 1, None
while True:
    h = get(f"https://kakuyomu.jp/publication/category/novel?page={page}")
    if total is None:
        m = re.search(r"全<!-- -->([\d,]+)<!-- -->件", h); total = int(m.group(1).replace(",", "")) if m else None
    found = set(re.findall(r'href="/publication/entry/(97[89]\d{10})"', h))
    if not found: break
    isbns |= found; print(page, len(found), "冊", len(isbns)); page += 1; time.sleep(1)
old = set(json.load(open(ROOT / "data/kakuyomu.json"))) if (ROOT / "data/kakuyomu.json").exists() else set()
if len(isbns) < max(500, len(old) * 0.9): raise SystemExit(f"{len(isbns)}件しか取れませんでした（前回 {len(old)} 件）")
isbns |= old  # 一覧から消えた本も、一度カクヨム発とわかった本はそのまま残す
json.dump(sorted(isbns), open(ROOT / "data/kakuyomu.json", "w"), indent=0)
print("カクヨム発の書籍", len(isbns), "／ 一覧の全件", total)
