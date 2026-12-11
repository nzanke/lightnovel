# ISBNで見つからなかった本を、読書メーターの検索（書名＋著者）で探し直す
import json, re, os, time, datetime, unicodedata
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parent.parent
LIMIT = int(os.environ.get("LIMIT", "0"))
books = {b["isbn"]: b for b in json.load(open(ROOT / "data/books.json"))}
p = ROOT / "data/bookmeter.json"; db = json.load(open(p))
today = datetime.date.today().isoformat()
def norm(s): return re.sub(r"[\s　・、。,.!?！？～〜―\-‐「」『』【】（）()\[\]]", "", unicodedata.normalize("NFKC", s)).lower()
def num(pat, h):
    m = re.search(pat, h, re.S); return int(m.group(1)) if m else None
todo = [i for i, v in db.items() if v.get("missing") and (os.environ.get("RETRY") or not v.get("searched")) and i in books]
if LIMIT: todo = todo[:LIMIT]
ok = ng = 0
with sync_playwright() as pw:
    br = pw.chromium.launch(); pg = br.new_page(locale="ja-JP")
    for i in todo:
        b = books[i]; title = re.sub(r"^【[^】]*】", "", b["title"]); author = b["author"].split("　")[0]
        found = None
        # 照合する文字列：巻数があれば巻数の数字まで（別の巻と取り違えないように）、なければ頭16文字
        akey = norm(author)[:2]  # 著者名の頭2文字も一致させる（漫画版との取り違えを防ぐ）
        nt = norm(title); mv = re.match(r"^(.*?\d+)", nt)
        key = mv.group(1) if mv and len(mv.group(1)) >= 4 else nt[:16]
        base = re.sub(r"[\s　]*[（(]?[0-9０-９]+[）)]?([\s　].*)?$", "", title).strip() or title
        vm = re.search(r"([0-9０-９]+)[）)]?([\s　].*)?$", title)
        vq = [f"{base} ({int(unicodedata.normalize('NFKC', vm.group(1)))})"] if vm else []
        for q in [i] + vq + [f"{base} {author}", base]:  # ISBN-13 → 読書メーター式の「書名 (巻)」 → 書名＋著者 → 書名
            pg.goto("https://bookmeter.com/search?keyword=" + __import__("urllib.parse").parse.quote(q), timeout=30000)
            pg.wait_for_timeout(3500)
            cands = pg.evaluate("""() => [...document.querySelectorAll("a[href*='/books/']")].filter(a => /\\/books\\/\\d+/.test(a.getAttribute('href'))).map(a => { const box = a.closest('li') || a.parentElement; const full = [...box.querySelectorAll('img[alt], [title]')].map(e => e.getAttribute('alt') || e.getAttribute('title')).join(' '); return {href: a.getAttribute('href'), text: full + ' ' + (box.innerText || '')}; })""")
            for c in cands:
                if not c["href"] or "/books/new" in c["href"]: continue
                head = norm(c["text"].split("\n")[0]) if c["text"] else ""
                if key and key in norm(c["text"]) and (not akey or akey in norm(c["text"])):
                    found = c["href"]; break
            if found: break
        if found:
            bid = found.rstrip("/").rsplit("/", 1)[-1]
            pg.goto("https://bookmeter.com/books/" + bid, timeout=30000); pg.wait_for_timeout(2000); h = pg.content()
            db[i] = {"id": bid, "reg": num(r'bm-details-side__pickup">(\d+)', h), "rev": num(r'感想・レビュー\s*</[^>]+>\s*<[^>]+>\s*(\d+)', h),
                     "pct": num(r'supplement__value average">(\d+)', h), "fetched": today, "via": "search",
                     "asin": (re.search(r"amazon\.co\.jp/dp/([A-Z0-9]{10})", h) or [None, None])[1]}
            ok += 1; print("見つけた", i, title[:30], "→", bid, db[i]["reg"])
        else:
            db[i]["searched"] = today; ng += 1; print("見つからない", i, title[:30], "照合語", key, "候補", len(cands))
            for c in cands[:8]: print("    候補:", re.sub(r"\s+", " ", c["text"] or "")[:60])
        time.sleep(2)
    br.close()
json.dump(db, open(p, "w"), ensure_ascii=False, indent=0)
print("見つけた", ok, "見つからない", ng)
