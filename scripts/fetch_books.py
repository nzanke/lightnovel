# ラノベの杜から書誌を取り込み、data/books.json に保存する
# 2025年以降：年のTSVに中身があればTSV、なければ月別の刊行一覧ページを使う
import csv, io, json, re, sys, time, datetime, urllib.request, html
from pathlib import Path

START_YEAR = 2025
ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (lightnovel-chumoku; +https://nzanke.github.io/lightnovel/)"

def get(url):
    for k in range(3):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30)
            return r.read()
        except Exception as e:
            if k == 2: raise
            time.sleep(3)

def from_tsv(year):
    raw = get(f"https://ranobe-mori.net/db/release/{year}.tsv").decode("cp932", "ignore")
    rows = list(csv.reader(io.StringIO(raw), delimiter="\t"))
    out = []
    for r in rows[1:]:
        if len(r) < 10 or not r[0].strip(): continue
        ym = r[0].strip()
        out.append({"date": f"{ym[:4]}-{ym[4:6]}", "label": r[1], "title": r[2], "author": r[3],
                    "illust": r[4], "isbn": r[5].replace("-", ""), "note": r[9]})
    return out

TAG = re.compile(r"<[^>]+>")
def clean(s): return html.unescape(TAG.sub("", s)).strip()

def from_month(y, m, tries=3):
    try:
        h = get(f"https://ranobe-mori.net/{y}/{m:02d}/").decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        if e.code == 404: return []  # まだページのない先の月
        raise
    # ページを最後まで受け取れたか、表の行の数と読み取った冊数が合うかを確かめ、合わなければ読み直す
    expect = h.count('<tr class="book-info">')
    if "</html>" not in h[-2000:] and tries > 1:
        time.sleep(5); return from_month(y, m, tries - 1)
    out = []
    # レーベルごとの見出し（h2）で区切る
    for sec in re.split(r'<h2 id="a\d+" class="entry-header">', h)[1:]:
        label = clean(sec.split("</h2>", 1)[0])
        for tbl in re.findall(r"<table class=\"book-list\d*\">(.*?)</table>", sec, re.S):
            heads = re.findall(r'<th class="book-([a-z]+)"', tbl)
            for tr in re.findall(r'<tr class="book-info">(.*?)</tr>', tbl, re.S):
                tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
                d = dict(zip(heads, tds))
                t = d.get("title", "")
                parts = re.split(r"<br\s*/?>", t)
                notes = [clean(p) for p in parts[1:]]
                award = " ".join(n for n in notes if n.startswith("["))
                day = clean(d.get("date", ""))
                out.append({"date": f"{y}-{m:02d}" + (f"-{int(day):02d}" if day.isdigit() else ""),
                            "label": clean(d["publisher"]) if "publisher" in d and '<th class="book-publisher">レーベル' in tbl else label,
                            "title": clean(parts[0]), "author": clean(d.get("author", "")),
                            "illust": clean(d.get("illust", "")), "isbn": clean(d.get("isbn", "")).replace("-", ""),
                            "note": award})
        time.sleep(0)
    if len(out) != expect:
        if tries > 1:
            time.sleep(5); return from_month(y, m, tries - 1)
        raise SystemExit(f"{y}年{m}月：表の行 {expect} に対して {len(out)} 冊しか読み取れませんでした")
    return out

def main():
    today = datetime.date.today()
    books = []
    for y in range(START_YEAR, today.year + 1):
        rows = from_tsv(y)
        if rows:
            print(y, "TSV", len(rows)); books += rows; continue
        last = today.month + 3 if y == today.year else 12
        for m in range(1, min(last, 12) + 1):
            rows = from_month(y, m); print(y, m, "月別", len(rows)); books += rows; time.sleep(1)
            if not rows and (y, m) <= (today.year, today.month): raise SystemExit(f"{y}年{m}月が0冊でした。ラノベの杜のページを確かめてください")
    if today.month >= 10:  # 翌年の予定分
        for m in range(1, today.month - 9 + 1):
            rows = from_month(today.year + 1, m); print(today.year + 1, m, "月別", len(rows)); books += rows
    seen, uniq = set(), []
    for b in books:
        k = b["isbn"] or (b["title"], b["author"])
        if k in seen: continue
        seen.add(k); uniq.append(b)
    (ROOT / "data").mkdir(exist_ok=True)
    json.dump(uniq, open(ROOT / "data/books.json", "w"), ensure_ascii=False, indent=0)
    print("合計", len(uniq))

if __name__ == "__main__":
    main()
