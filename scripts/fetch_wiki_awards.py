# Wikipedia「Category:ライトノベルの文学賞」の賞の記事を、特別:データ書き出し（Special:Export）でまとめて取り、
# 受賞作の一覧表から「回・賞・書名（刊行時の書名）・著者」を読んで data/wiki_awards.json に保存する。全部の回を残す（著者の受賞歴に使う）
import html, json, re, sys, urllib.parse, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
UA = "lightnovel-chumoku/1.0 (https://nzanke.github.io/lightnovel/)"
PAGES = ["アース・スターノベル大賞", "MF文庫Jライトノベル新人賞", "オーバーラップWEB小説大賞", "オーバーラップ文庫大賞", "カクヨムWeb小説コンテスト",
         "京都アニメーション大賞", "講談社ラノベ文庫新人賞", "GA文庫大賞", "ジャンプ小説新人賞", "集英社WEB小説大賞", "集英社ライトノベル新人賞",
         "小学館ライトノベル大賞", "スニーカー大賞", "電撃小説大賞", "ドリコムメディア大賞", "ネット小説大賞", "ファンタジア大賞"]
def export(pages):
    data = urllib.parse.urlencode({"pages": "\n".join(pages), "curonly": "1"}).encode()
    req = urllib.request.Request("https://ja.wikipedia.org/w/index.php?title=Special:Export&action=submit", data=data, headers={"User-Agent": UA})
    x = urllib.request.urlopen(req, timeout=120).read().decode("utf-8")
    return {t: html.unescape(b) for t, b in re.findall(r"<title>([^<]*)</title>.*?<text[^>]*>(.*?)</text>", x, re.S)}
def clean(c):
    c = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", c, flags=re.S)
    c = re.sub(r"\{\{(?:Efn|efn|R|Refnest|refnest)[^{}]*\}\}", "", c)
    for _ in range(3): c = re.sub(r"\{\{(?:center|small|nowrap|ruby)\|([^{}]*)\}\}", lambda m: m.group(1).split("|")[0], c)
    c = re.sub(r"\{\{[^{}]*\}\}", "", c)
    # 書式の指定（style="..."| など）を外す。[[ ]] の中の | は残す
    m = re.match(r'^\s*(?:(?:rowspan|colspan|style|align|class)\s*=\s*"?[^|\[]*?"?\s*)+\|(?!\|)', c)
    if m: c = c[m.end():]
    return c.strip()
def links(c):
    """セルの中の書名の候補：[[記事|表示]] の表示と記事名、'' '' の囲み、地の文"""
    out = []
    for a, b in re.findall(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", c):
        out += [b or a, a]
    t = re.sub(r"\[\[(?:[^\]|]+\|)?([^\]]+)\]\]", r"\1", c)
    t = re.sub(r"<br\s*/?>", "\n", t); t = re.sub(r"<[^>]+>|'''?", "", t)
    out += [x.strip("（）() 　") for x in re.split(r"\n|（|）", t) if x.strip("（）() 　")]
    return [re.sub(r"\s*\(.*?\)$", "", x).strip() for x in out if len(x.strip()) >= 2]
PRIZE = re.compile(r"賞|佳作|入選|優秀|グランプリ|特別|奨励")
def parse(name, s):
    res, rnd, year, prize = [], None, 0, ""
    for tbl in re.findall(r"\{\|(.*?)\n\|\}", s, re.S):
        for row in re.split(r"\n\|-[^\n]*", tbl):
            row = row.strip()
            if not row.startswith("|") or row.startswith("|+"): continue
            cells = [clean(c) for c in re.split(r"\|\||\n\|", row[1:])]
            cells = [c for c in cells if c]
            rest = []
            for c in cells:
                plain = re.sub(r"<br\s*/?>", "", re.sub(r"\[\[(?:[^\]|]+\|)?([^\]]+)\]\]", r"\1", c))
                m = re.match(r"第\s*(\d+)\s*回", plain)
                if m and len(plain) < 30:
                    rnd = int(m.group(1)); y = re.search(r"(20\d\d)年", plain); year = int(y.group(1)) if y else year; prize = ""; continue
                if PRIZE.search(plain) and len(plain) <= 20 and "[[" not in c: prize = re.sub(r"\s", "", plain); continue
                rest.append(c)
            if rnd is None or not rest or not prize: continue
            title, author = rest[0], (rest[1] if len(rest) > 1 else "")
            res.append({"award": f"第{rnd}回{name}〈{prize}〉", "year": year, "titles": links(title), "author": links(author)[:2]})
    return res
if __name__ == "__main__":
    pages = export(PAGES)
    out = []
    for n in PAGES:
        r = parse(n, pages.get(n, "")); out += r; print(n, len(r), "件")
    if len(out) < 50: raise SystemExit(f"{len(out)}件しか取れませんでした")
    json.dump(out, open(ROOT / "data/wiki_awards.json", "w"), ensure_ascii=False, indent=0)
