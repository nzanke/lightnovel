# data/books.json ＋ 評価データ → docs/data/index.json と docs/data/YYYY-MM.json（サイトが読むデータ）
import json, re, os, unicodedata, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 日本時間の今日を基準に、表示する月と、評価を取り直す月を決める
TODAY = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date()
def month_add(ym, k):
    y, m = map(int, ym.split("-")); m += k
    while m < 1: y -= 1; m += 12
    while m > 12: y += 1; m -= 12
    return f"{y}-{m:02d}"
THIS_MONTH = f"{TODAY.year}-{TODAY.month:02d}"
FIRST_MONTH = "2025-01"
# 表示する発売月：2025年1月から前月まで（環境変数 MONTHS で上書きできる）
MONTHS = [m for m in os.environ.get("MONTHS", "").split(",") if m] or \
    [month_add(FIRST_MONTH, k) for k in range(0, 1000) if month_add(FIRST_MONTH, k) < THIS_MONTH]
# 毎月取り直す発売月：前月から3か月分（12月の更新なら9〜11月）。それより前の本は、まだ取っていない本だけ1回取る
RECENT = [month_add(THIS_MONTH, -k) for k in (1, 2, 3)]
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
VOL = re.compile(r"^(?P<base>.+?)[\s　]*(?:第(?P<d>\d+)(?:巻|章|部|幕|集|弾)|(?:Ep|EP|ep|Vol|VOL|vol|Lv|LV|No)\.?[\s　]*(?P<e>\d+)|#(?P<h>\d+)|[（(](?P<p>\d+)[）)]|(?<!\d)(?<!\d\.)(?P<n>\d+(?:\.\d)?)(?!\.\d)|(?P<r>[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ])|(?P<R>[IVXL]{1,6})|[（(<＜]?(?P<u>[上中下])[）)>＞]?|(?P<plus>＋|\+))(?=$|[\s　―～〜~\-‐「『（(【<＜、,:：]|\.(?!\d))(?P<sub>.*)$")

def nfkc(s): return unicodedata.normalize("NFKC", s)
KD = {"一":1,"二":2,"三":3,"四":4,"五":5,"六":6,"七":7,"八":8,"九":9}
def kanji_num(k):
    if k == "十": return 10
    if "十" in k:
        a, b = k.split("十", 1)
        return (KD.get(a, 1) if a else 1) * 10 + (KD.get(b, 0) if b else 0)
    return KD.get(k)
KVOL = re.compile(r"^(?P<base>.+?)[\s　]+(?P<k>[一二三四五六七八九十]{1,3})(?=$|[\s　、,～〜~（(])(?P<sub>.*)$")
SHORT = re.compile(r"短編|断章[\s　]*[0-9０-９]")
def key(s): return re.sub(r"[\s　・、。,.!?！？～〜―\-‐「」『』【】（）()\[\]]", "", nfkc(s)).lower()

def parse_title(t):
    t0 = re.sub(r"^【[^】]*】", "", t).strip()
    km = KVOL.match(nfkc(t0))
    if km and kanji_num(km["k"]): return km["base"], kanji_num(km["k"]), True
    m = VOL.match(nfkc(t0))
    if not m: return nfkc(t0), 1, False
    base = m["base"]
    if m["R"] and len(m["R"]) == 1 and re.search(r"[A-Za-z]$", base): return nfkc(t0), 1, False  # 「DAEMON X MACHINA」の X などは巻数ではない
    if m["d"] or m["e"] or m["h"] or m["p"] or m["n"]:
        x = float(m["d"] or m["e"] or m["h"] or m["p"] or m["n"]); v = int(x) if x == int(x) else x  # 「8.5」巻はそのまま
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

REISSUE = re.compile(r"新装版|完全版|文庫版|愛蔵版|上製版|新版|改訂版|合本版|特装版|限定版|特典付[^　 ]*|小冊子付[^　 ]*|ドラマ[ＣC][ＤD]付[^　 ]*|【[^】]*】")
def tkey(t):
    """書名の比較用：出し直しの語・記号・空白を除いて正規化"""
    return re.sub(r"[\s　・、。,.!?！？～〜―\-‐「」『』【】（）()\[\]:：]", "", REISSUE.sub("", nfkc(t))).lower()
def akey(a):
    """著者の比較用：最初の名前だけ（原作・イラストなどの添え書きを除く）"""
    a = re.sub(r"^(原作|原案|著|作|文|脚本)[：:]", "", nfkc(a).strip())
    a = re.split(r"[\s　]*(?:原作|原案|イラスト|キャラクター原案|キャラクターデザイン|作画|監修|協力|著|訳)[：:]|[／/,、]", a)[0]
    return re.sub(r"[\s　・]", "", a).lower()
def cp(x, y):
    n = 0
    for c1, c2 in zip(x, y):
        if c1 != c2: break
        n += 1
    return n

STOPWORDS = json.load(open(Path(__file__).resolve().parent / "series_stopwords.json"))
STOP = re.compile("|".join(re.escape(tkey(w)) for w in sorted(STOPWORDS, key=len, reverse=True)))
def series_name(t):
    """シリーズの名前：最初の本の書名から、出し直しの語と末尾の巻数・副題を除く"""
    t = re.sub(r"^【[^】]*】", "", REISSUE.sub("", nfkc(t))).strip()
    base, v, numbered = parse_title(t)
    return (base if numbered else t).strip("　 ")

def assign_series(rows):
    """同じ著者で、書名の頭6文字以上（短い書名は丸ごと）が一致する本を同じシリーズとし、発売順に巻数を数える。
    出し直し（新装版・文庫化など、同じ書名がすでにある本）は数えず、元の本と同じ巻数にする"""
    rows.sort(key=lambda r: r["date"])
    by_author = {}
    for r in rows:
        t = tkey(r["title"])
        if not t: continue
        re_ed = "新装|" if re.search(r"新装版|完全版|愛蔵版|合本版|改訂版", nfkc(r["title"])) else ""
        lst = by_author.setdefault(re_ed + akey(r["author"]), [])
        best, bl = None, 0
        # 途中の一致を比べるときは、「～」で囲んだ説明的な副題と決まり文句を外す（外した所で文字列を区切る）
        tm = STOP.sub("|", tkey(re.sub(r"[～〜~][^～〜~]*[～〜~]?", "|", nfkc(r["title"]))))
        grams = {k for part in tm.split("|") for k in (part[j:j + 6] for j in range(len(part) - 5))}
        # 漫画ランキングと同じく、末尾の巻数（と後ろの副題）を切り離した作品名が一致すれば、長さに関係なく同じシリーズ
        base, _, _ = parse_title(re.sub(r"^【[^】]*】", "", REISSUE.sub("", nfkc(r["title"]))).strip())
        bk = tkey(base)
        for sr in lst:
            if bk and bk in sr["bases"]:
                if 100 > bl: best, bl = sr, 100
                continue
            l = cp(sr["rep"], t)
            pre = l >= min(5, len(sr["rep"]), len(t))
            # 頭5文字（短い書名は丸ごと）が一致するか、決まり文句以外の所で6文字続けて同じ部分がある（それまでのどの巻とでもよい）
            ok = pre or bool(grams & sr["grams"])
            score = l if pre else 0.5
            if ok and score > bl: best, bl = sr, score
        if best is None:
            best = {"rep": t, "titles": {}, "n": 0, "grams": set(), "bases": set(), "id": f"{akey(r['author'])}|{t[:12]}", "name": r["title"], "label": r["label"], "author": r["author"], "first": r["date"]}
            lst.append(best)
        best["grams"] |= grams
        if bk: best["bases"].add(bk)
        if t in best["titles"]:
            r["vol"] = best["titles"][t]; r["reissue"] = True
        else:
            best["n"] += 1; best["titles"][t] = best["n"]; r["vol"] = best["n"]; r["reissue"] = False
        r["series"] = best
    return rows

def number_volumes(rows):
    """書名に巻数が入っているシリーズは、書名の数字をそのまま巻数にする。数字のない本は「他」（vol=None）。
    ただしシリーズで最初に出た本に数字がなければ1巻とする（『イット』→『イット 2』の形）。
    巻数の入っていないシリーズは、assign_series が数えた出た順の巻数のまま"""
    by = {}
    for r in rows:
        if "series" in r: by.setdefault(r["series"]["id"], []).append(r)
    for rs in by.values():
        parsed = []
        for r in rs:
            t = re.sub(r"^【[^】]*】", "", REISSUE.sub("", nfkc(r["title"]))).strip()
            _, v, numbered = parse_title(t)
            parsed.append(v if numbered and v is not None else None)
        if not any(v is not None for v in parsed): continue
        first = min(range(len(rs)), key=lambda i: rs[i]["date"])
        for i, r in enumerate(rs):
            r["vol"] = parsed[i] if parsed[i] is not None else (1 if i == first else None)
        rs[0]["series"]["numbered"] = True

def main():
    books = [b for b in json.load(open(ROOT / "data/books.json")) if b["label"] not in EXCLUDE_LABEL]
    hist = [{"date": d, "label": l, "title": t, "author": a, "isbn": "", "note": ""} for d, l, t, a in load("data/history.json") or [] if l not in EXCLUDE_LABEL and not EDITION.search(t)]
    bm, amz = load("data/bookmeter.json"), load("data/amazon.json")
    KAKU = set(load("data/kakuyomu.json") or [])  # カクヨム発の書籍のISBN
    WEB = set(load("data/web.json") or [])  # ハーメルン・ノクターンなど、手で追加するウェブ発のISBN
    nr = load("data/narou.json") or {"isbn": [], "title": []}
    NAROU = set(nr["isbn"])  # 小説家になろう発の書籍のISBN
    NAROU_T = {}  # ISBN のない書報は、発売月と書名で照らす
    for m, t in nr["title"]: NAROU_T.setdefault(m, []).append(tkey(t))
    def is_narou(b):
        if b["isbn"] in NAROU: return True
        k = tkey(b["title"])
        return any(x == k or (len(x) >= 8 and k.startswith(x)) or (len(k) >= 8 and x.startswith(k)) for x in NAROU_T.get(b["date"][:7], []))
    over = json.load(open(ROOT / "scripts/volume_overrides.json")) if (ROOT / "scripts/volume_overrides.json").exists() else {}
    # 特装版など同時に出た別版は数えない（通常版と同じ巻）
    for b in books: b["edition"] = bool(EDITION.search(b["title"]))
    assign_series(hist + [b for b in books if not b["edition"]])
    number_volumes(hist + [b for b in books if not b["edition"]])
    # ラノベニュースオンラインアワードの結果を、その月（前後1か月まで）の本の書名と照らし合わせる
    lnaw, unmatched = {}, []
    for art in (load("data/ln_award.json") or {}).values():
        ym = art["month"]
        for aw in art["awards"]:
            k = tkey(aw["title"]); hit = None
            nodig = lambda x: re.sub(r"lv\.?|#|\d+", "", x)
            # ①そのまま ②数字・Lv.・# を除いて ③頭の10文字以上かつ短い方の6割以上が一致（誤字の吸収）、の順に照らす
            for step in (1, 2, 3):
                for d in (0, 1, -1):
                    mon = month_add(ym, d)
                    for b in books:
                        if b["edition"] or not b["date"].startswith(mon): continue
                        bk = tkey(b["title"])
                        if step == 1: ok = bk == k or bk.startswith(k) or k.startswith(bk)
                        elif step == 2: x, y = nodig(bk), nodig(k); ok = bool(y) and (x == y or x.startswith(y) or y.startswith(x))
                        else: l = cp(bk, k); ok = l >= 10 and l >= 0.6 * min(len(bk), len(k))
                        if ok: hit = b; break
                    if hit: break
                if hit: break
            y, m = ym.split("-")
            label = f"ラノベニュースオンラインアワード{y}年{int(m)}月刊 {aw['division']}"
            if hit: lnaw.setdefault(hit["isbn"], []).append(label)
            else: unmatched.append(f"{ym} {aw['title']}")
    # 「文学賞の世界」の受賞作（ラノベの杜で受賞の書き込みが抜けている本を補う）。刊行月±1か月で、書名か著者が合う本
    for pz in load("data/prizes.json") or []:
        if pz["pub"] < "2024-12": continue
        k, ak, hit = tkey(pz["title"]), akey(pz["author"]), None
        for d in (0, 1, -1):
            for b in books:
                if b["edition"] or not b["date"].startswith(month_add(pz["pub"], d)): continue
                bk = tkey(b["title"])
                if bk == k or (min(len(bk), len(k)) >= 6 and (bk.startswith(k) or k.startswith(bk))) or akey(b["author"]) == ak: hit = b; break
            if hit: break
        if not hit: unmatched.append(f"{pz['pub']} {pz['title']}"); continue
        rnd = re.match(r"第(\d+)回(.+?)〈", pz["award"])
        have = hit["note"] + " ".join(lnaw.get(hit["isbn"], []))
        if rnd and f"第{rnd.group(1)}回{rnd.group(2)}" in have: continue  # ラノベの杜に書き込みがあれば重ねない
        lnaw.setdefault(hit["isbn"], []).append("[" + pz["award"] + "]")
    # Wikipedia の賞の記事の受賞作。刊行月がないので、書名（応募時か刊行時）と著者の両方が合う1巻目の本に付ける
    firsts = [b for b in books if not b["edition"] and b["vol"] == 1 and not b["reissue"]]
    wiki_hit = 0
    for wa in load("data/wiki_awards.json") or []:
        if wa["year"] < 2020: continue
        ks = {tkey(t) for t in wa["titles"]} - {""}
        aks = {akey(a) for a in wa["author"]} - {""}
        rnd = re.match(r"第(\d+)回(.+?)〈", wa["award"])
        for b in firsts:
            bk = tkey(b["title"])
            if not any(bk == k or (len(k) >= 6 and bk.startswith(k)) or (len(bk) >= 6 and k.startswith(bk)) for k in ks): continue
            if aks and akey(b["author"]) not in aks: continue
            have = nfkc(b["note"] + " ".join(lnaw.get(b["isbn"], []))).lower()
            if rnd and nfkc(f"第{rnd.group(1)}回{rnd.group(2)}").lower() in have: continue
            lnaw.setdefault(b["isbn"], []).append("[" + wa["award"] + "]"); wiki_hit += 1
    print("Wikipedia の受賞作で補った本", wiki_hit)
    # レーベルの新人賞（発表ページを手で写したもの）。応募時の書名は刊行時と違うことが多いので、
    # そのレーベルの1巻目で、著者か書名の頭が合う本に付ける
    tmatch = lambda wa, bk: any(len(k) >= 6 and (bk.startswith(k) or k.startswith(bk)) for k in {tkey(t) for t in wa["titles"]} - {""})
    anorm = lambda x: re.sub(r"\s", "", nfkc(x)).replace("＜", "〈").replace("＞", "〉").lower()
    def rkey(x):
        x = anorm(x)
        m = re.search(r"(第\d+回HJ小説大賞|HJ小説大賞\d{4})(前期|中期|後期)", x) or re.search(r"第\d+回[^〈\[]+", x)
        return m[0] if m else None
    for name, path, label_ok in [("HJ小説大賞", "data/hj_awards.json", lambda l: "HJ" in l),
                                 ("講談社ラノベ文庫新人賞", "data/kodansha_awards.json", lambda l: l == "講談社ラノベ文庫"),
                                 ("集英社ライトノベル新人賞", "data/shueisha_awards.json", lambda l: l == "ダッシュエックス文庫"),
                                 ("手追加の受賞", "data/awards_manual.json", lambda l: True)]:
        hit_n = 0
        awards_src = load(path) or []
        for b in firsts:
            if not label_ok(b["label"]): continue
            bk = tkey(b["title"])
            cand = [wa for wa in awards_src if int(b["date"][:4]) >= wa["year"] and wa.get("label", b["label"]) == b["label"]]
            hit = [wa for wa in cand if tmatch(wa, bk)]  # 書名が合うものを優先。合わなければ著者で合わせる（著者に受賞が1つだけのとき）
            if not hit:
                hit = [wa for wa in cand if akey(b["author"]) in {akey(a) for a in wa["author"]}]
                if len(hit) != 1: continue
            have = anorm(b["note"] + " ".join(lnaw.get(b["isbn"], [])))
            for wa in hit[:1]:
                k = rkey(wa["award"])
                if k and k in have: continue  # ラノベの杜に同じ回の書き込みがあれば重ねない
                lnaw.setdefault(b["isbn"], []).append("[" + wa["award"] + "]"); hit_n += 1
        print(name + "で補った本", hit_n)
    if unmatched: print("アワードの照合で見つからない本", len(unmatched), unmatched[:10])
    # 新人のデビュー作：その著者が1975年以降の記録で初めて出てくる月の本（新装版などは除く）
    # 1975〜2024年の記録にないレーベル（TLなど、2026年に取り込みを広げた分）は判定しない
    HLAB = {b["label"] for b in hist if b["date"] < "2024"}
    def dkey(a):
        a = re.split(r"[\s　]*(?:原作|原案|監修|イラスト|キャラクター|作画|協力|訳)|[／/,、＆&]", re.sub(r"^(原作|原案|著|作|文)[：:]", "", nfkc(a).strip()))[0]
        return re.sub(r"[\s　・]", "", a).lower()
    first = {}
    for b in hist + books:
        if b.get("reissue") or b.get("edition"): continue
        k = dkey(b["author"])
        if k and (k not in first or b["date"][:7] < first[k]): first[k] = b["date"][:7]
    COVER = {k: v for k, v in (load("scripts/category_overrides.json") or {}).items() if not k.startswith("_")}  # 本ごとの分類の手直し
    out_books, used = [], {}
    for b in books:
        if b["edition"] or not any(b["date"].startswith(m) for m in MONTHS): continue  # 特装版などは数えも表示もしない
        s = b["series"]
        v = int(over[b["isbn"]]) if b["isbn"] in over else b["vol"]  # 手で直す表を最優先
        a, r = amz.get(b["isbn"], {}), bm.get(b["isbn"], {})
        used[s["id"]] = s
        out_books.append({
            "d": b["date"], "l": b["label"], "c": COVER.get(b["isbn"]) or CAT.get(b["label"], "その他"), "f": fmt_of(b["label"]), "t": b["title"], "a": b["author"], "i": b["illust"], "isbn": b["isbn"],
            "asin": r.get("asin") or a.get("asin") or isbn10(b["isbn"]),  # 読書メーターの番号（紙の本）を優先
            "v": v, "sh": False, "kk": b["isbn"] in KAKU, "nr": is_narou(b), "web": b["isbn"] in KAKU or b["isbn"] in WEB or is_narou(b), "ak": dkey(b["author"]),
            "db": v == 1 and not b["reissue"] and b["label"] in HLAB and CAT.get(b["label"]) != "ティーンズラブ" and first.get(dkey(b["author"])) == b["date"][:7], "s": s["id"], "aw": " ".join(([b["note"]] if b["note"].startswith("[") else []) + lnaw.get(b["isbn"], [])),
            "new": v == 1 and not b["reissue"],
            "ar": a.get("rating"), "ac": a.get("count"), "br": r.get("reg"), "bv": r.get("rev"), "bp": r.get("pct"), "bid": r.get("id"), "bam": r.get("asin"),
        })
    awards = {}
    for b in books:
        if b["note"].startswith("["): awards.setdefault(b["series"]["id"], set()).add(b["note"])
        for a in lnaw.get(b["isbn"], []): awards.setdefault(b["series"]["id"], set()).add(a)
    out_series = {k: {"n": series_name(s["name"]), "a": s["author"], "l": s["label"], "max": s["n"], "aw": sorted(awards.get(k, [])), "f": s["first"]} for k, s in used.items()}
    for b in out_books: b["score"] = (b["ac"] or 0) + (b["br"] or 0)  # 注目度＝Amazonの評価の数＋読書メーターの登録数
    # サイトのデータは月ごとのファイルに分ける（サイトは選んだ月の分だけ読む）
    import shutil
    out = ROOT / "docs/data"
    if out.exists(): shutil.rmtree(out)
    out.mkdir(parents=True)
    by_month = {}
    for b in out_books: by_month.setdefault(b["d"][:7], []).append(b)
    for ym, bs in by_month.items():
        sids = {b["s"] for b in bs}
        json.dump({"books": bs, "series": {k: v for k, v in out_series.items() if k in sids}},
                  open(out / f"{ym}.json", "w"), ensure_ascii=False, separators=(",", ":"))
    json.dump({"cats": ["ラノベ・文庫", "ラノベ・単行本", "女性向け・文庫", "女性向け・単行本", "ティーンズラブ", "一般・文庫", "一般・単行本", "その他"],
               "updated": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M"),
               "months": sorted(by_month, reverse=True)},
              open(out / "index.json", "w"), ensure_ascii=False, separators=(",", ":"))
    # 著者ごとの作品履歴（1975年からの記録をシリーズ単位で）と受賞歴。サイトは著者を押したときだけ読む
    shown = {b["ak"] for b in out_books}
    au = {}
    for r in hist + [b for b in books if not b["edition"]]:
        k = dkey(r["author"])
        if k not in shown: continue
        a = au.setdefault(k, {"n": r["author"], "s": {}, "aw": []})
        sr = r["series"]; e = a["s"].setdefault(sr["id"], [series_name(sr["name"]), r["label"], r["date"][:7], r["date"][:7], 0])
        e[3] = max(e[3], r["date"][:7]); e[4] += 1
        for x in ([r["note"]] if r.get("note", "").startswith("[") else []) + lnaw.get(r.get("isbn", ""), []):
            x = x.strip("[]")
            if x not in a["aw"]: a["aw"].append(x)
    for src in (load("data/prizes.json") or [], load("data/wiki_awards.json") or [], load("data/hj_awards.json") or [], load("data/kodansha_awards.json") or [], load("data/shueisha_awards.json") or [], load("data/awards_manual.json") or []):
        for pz in src:
            names = [pz["author"]] if isinstance(pz["author"], str) else pz["author"]
            titles = [pz["title"]] if "title" in pz else pz["titles"][:1]
            for nm in names:
                k = dkey(nm)
                if k in au:
                    have = nfkc(" ".join(au[k]["aw"])).lower()
                    rnd = re.match(r"第(\d+)回(.+?)〈", pz["award"])
                    if not ((rnd and nfkc(f"第{rnd.group(1)}回{rnd.group(2)}").lower() in have) or nfkc(pz["award"]).lower() in have):
                        au[k]["aw"].append(pz["award"] + (f"『{titles[0]}』" if titles else ""))
                    break
    out_au = {k: {"n": a["n"], "aw": a["aw"], "s": sorted(a["s"].values(), key=lambda e: e[2])} for k, a in au.items()}
    json.dump(out_au, open(out / "authors.json", "w"), ensure_ascii=False, separators=(",", ":"))
    print("著者", len(out_au), "受賞歴あり", sum(1 for a in out_au.values() if a["aw"]))
    (ROOT / "docs/data.json").unlink(missing_ok=True)
    # 評価を取りに行く対象（拡張機能・読書メーター取得が読む）
    targets = [b["isbn"] for b in out_books if b["isbn"] and (b["d"][:7] in RECENT or b["isbn"] not in amz or b["isbn"] not in bm)]
    json.dump(targets, open(ROOT / "docs/targets.json", "w"))
    print("取り直す月", RECENT, "評価を取りに行く本", len(targets), "（うち直近3か月", sum(1 for b in out_books if b["d"][:7] in RECENT), "）")
    print("本", len(out_books), "シリーズ", len(out_series), "新シリーズ", sum(b["new"] for b in out_books), "デビュー作", sum(b["db"] for b in out_books), "なろう発", sum(b["nr"] for b in out_books), "カクヨム発", sum(b["kk"] for b in out_books), "ウェブ発", sum(b["web"] for b in out_books))

if __name__ == "__main__":
    main()
