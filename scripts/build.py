# data/books.json ＋ 評価データ → docs/data.json（サイトが読むデータ）
import json, re, os, unicodedata, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MONTHS = [m for m in os.environ.get("MONTHS", "2026-10").split(",") if m]  # 表示する発売月
MONTHS_ALL = MONTHS

EXCLUDE_LABEL = ("コミック化",)
EDITION = re.compile(r"特装版|限定版|特典付|小冊子付|ドラマＣＤ付|ドラマCD付|同梱版|【[^】]*付[^】]*】|ボックス|BOX")
ROMAN = {"Ⅰ":1,"Ⅱ":2,"Ⅲ":3,"Ⅳ":4,"Ⅴ":5,"Ⅵ":6,"Ⅶ":7,"Ⅷ":8,"Ⅸ":9,"Ⅹ":10}
def roman(s):
    v = {"I":1,"V":5,"X":10,"L":50}; t = 0
    for a, b in zip(s, s[1:] + " "):
        t += -v[a] if b in v and v[b] > v[a] else v[a]
    return t
# タイトル末尾近くの巻数：数字（全角・半角・括弧つき）、ローマ数字、上中下
VOL = re.compile(r"^(?P<base>.+?)[\s　]*(?:[（(](?P<p>\d+)[）)]|(?P<n>\d+)|(?P<r>[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ])|(?P<R>[IVXL]{1,6})|(?P<u>[上中下])|(?P<plus>＋|\+))(?=$|[\s　―～〜\-‐])(?P<sub>.*)$")

def nfkc(s): return unicodedata.normalize("NFKC", s)
KD = {"一":1,"二":2,"三":3,"四":4,"五":5,"六":6,"七":7,"八":8,"九":9}
def kanji_num(k):
    if k == "十": return 10
    if "十" in k:
        a, b = k.split("十", 1)
        return (KD.get(a, 1) if a else 1) * 10 + (KD.get(b, 0) if b else 0)
    return KD.get(k)
KVOL = re.compile(r"^(?P<base>.+?)[\s　]+(?P<k>[一二三四五六七八九十]{1,3})(?=$|[\s　])(?P<sub>.*)$")
SHORT = re.compile(r"短編|断章[\s　]*[0-9０-９]")
def key(s): return re.sub(r"[\s　・、。,.!?！？～〜―\-‐「」『』【】（）()\[\]]", "", nfkc(s)).lower()

def parse_title(t):
    t0 = re.sub(r"^【[^】]*】", "", t).strip()
    km = KVOL.match(nfkc(t0))
    if km and kanji_num(km["k"]): return km["base"], kanji_num(km["k"]), True
    m = VOL.match(nfkc(t0))
    if not m: return nfkc(t0), 1, False
    base = m["base"]
    if m["p"] or m["n"]: v = int(m["p"] or m["n"])
    elif m["r"]: v = ROMAN[m["r"]]
    elif m["R"]: v = roman(m["R"])
    elif m["u"]: v = {"上":1,"中":2,"下":3}[m["u"]]
    else: v = None  # ＋などの番外
    if v is not None and v > 300: return nfkc(t0), 1, False  # 年号などの誤検出
    return base, v, True

def isbn10(i13):
    if len(i13) != 13 or not i13.isdigit() or not i13.startswith("978"): return ""  # 979はISBN-10にできない
    b = i13[3:12]; s = sum((10-k)*int(c) for k, c in enumerate(b)); c = (11 - s % 11) % 11
    return b + ("X" if c == 10 else str(c))

CAT = json.load(open(Path(__file__).resolve().parent / "categories.json"))
def fmt_of(label):
    c = CAT.get(label, "")
    if c.endswith("文庫") or "文庫" in label: return "文"
    return "単"
def load(p):
    p = ROOT / p
    return json.load(open(p)) if p.exists() else {}

def main():
    books = [b for b in json.load(open(ROOT / "data/books.json")) if b["label"] not in EXCLUDE_LABEL]
    bm, amz = load("data/bookmeter.json"), load("data/amazon.json")
    vols = load("data/volumes.json")
    over = json.load(open(ROOT / "scripts/volume_overrides.json")) if (ROOT / "scripts/volume_overrides.json").exists() else {}
    series = {}
    for b in books:
        b["edition"] = bool(EDITION.search(b["title"]))
        base, v, numbered = parse_title(b["title"])
        b["short"] = bool(SHORT.search(b["title"]))
        if not numbered and vols.get(b["isbn"], {}).get("vol"):  # タイトルに巻数がない本は国会図書館の巻次で
            mv = re.search(r"\d+", nfkc(vols[b["isbn"]]["vol"]))
            if mv: v = int(mv.group()); numbered = True
        if b["isbn"] in over: v = int(over[b["isbn"]]); numbered = True  # 手で直す表を最優先
        if b["short"]: v = None
        b["vol"] = v
        k = key(base) + "|" + key(b["author"].split("　")[0])
        b["skey"] = k
        s = series.setdefault(k, {"name": base, "author": b["author"], "label": b["label"], "vols": set(), "awards": set(), "first": b["date"], "isbns": []})
        if v: s["vols"].add(v)
        if b["note"].startswith("["): s["awards"].add(b["note"])
        s["first"] = min(s["first"], b["date"])
        if not b["edition"]: s["isbns"].append(b["isbn"])
    # 番号なしのタイトルが、番号つきの続巻と同じシリーズなら1巻とみなす（上で key をそろえているので自動で一致する）
    out_books = []
    for b in books:
        if b["edition"] or not any(b["date"].startswith(m) for m in MONTHS): continue
        s = series[b["skey"]]
        a, r = amz.get(b["isbn"], {}), bm.get(b["isbn"], {})
        out_books.append({
            "d": b["date"], "l": b["label"], "c": CAT.get(b["label"], "その他"), "f": fmt_of(b["label"]), "t": b["title"], "a": b["author"], "i": b["illust"], "isbn": b["isbn"], "asin": a.get("asin") or r.get("asin") or isbn10(b["isbn"]),
            "v": b["vol"], "sh": b["short"], "s": b["skey"], "aw": b["note"] if b["note"].startswith("[") else "",
            "ar": a.get("rating"), "ac": a.get("count"), "br": r.get("reg"), "bv": r.get("rev"), "bp": r.get("pct"), "bid": r.get("id"), "bam": r.get("asin"),
        })
    used = {b["s"] for b in out_books}
    out_series = {k: {"n": s["name"], "a": s["author"], "l": s["label"], "max": max(s["vols"]) if s["vols"] else 1,
                      "aw": sorted(s["awards"]), "f": s["first"]} for k, s in series.items() if k in used}
    for b in out_books:
        b["new"] = not b["sh"] and ((b["v"] == 1 and out_series[b["s"]]["f"] == b["d"]) or (b["v"] == 1 and out_series[b["s"]]["max"] == 1))
        b["score"] = (b["ac"] or 0) + (b["br"] or 0)
    (ROOT / "docs").mkdir(exist_ok=True)
    json.dump({"cats": ["ラノベ・文庫", "ラノベ・単行本", "女性向け・文庫", "女性向け・単行本", "ティーンズラブ", "一般・文庫", "一般・単行本", "その他"], "updated": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M"),
               "months": MONTHS, "books": out_books, "series": out_series},
              open(ROOT / "docs/data.json", "w"), ensure_ascii=False, separators=(",", ":"))
    # 評価を取りに行く対象（拡張機能・読書メーター取得が読む）
    json.dump([b["isbn"] for b in out_books if b["isbn"]], open(ROOT / "docs/targets.json", "w"))
    print("本", len(out_books), "シリーズ", len(out_series), "新シリーズ", sum(b["new"] for b in out_books))

if __name__ == "__main__":
    main()
