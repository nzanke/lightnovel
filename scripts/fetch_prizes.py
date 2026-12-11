# 「文学賞の世界」（prizesworld.com）のライトノベルの賞のページから、受賞作と刊行年月・レーベルを集めて data/prizes.json に保存する
# ラノベの杜は受賞の書き込みが抜けることがあるので、こちらで補う（例：第32回電撃小説大賞〈金賞〉『歌姫を殺したい』）
# 賞のページは一覧ページ（menu_lightnovel.htm）のリンクから取る。2024年以降に刊行された受賞作だけ残す
import html, json, re, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (lightnovel-chumoku; +https://nzanke.github.io/lightnovel/)"
BASE = "https://prizesworld.com/prizes/"
def get(u):
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60).read().decode("utf-8", "ignore")
        except Exception:
            if k == 2: raise
            time.sleep(5)
def text(x): return re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]+>", "", x or "")))
def parse(h):
    name = re.sub(r"受賞作.*", "", text(re.search(r"<title>(.*?)</title>", h).group(1)))
    out = []
    for blk in re.split(r'<table class="ls_verseheader"', h)[1:]:
        rnd = re.search(r'verse_num">(\d+)<', blk); rnd = rnd.group(1) if rnd else ""
        for tbl in re.findall(r'<table class="ls_novel">(.*?)</table>', blk, re.S):
            prize = ""
            for tr in re.findall(r"<tr>(.*?)</tr>", tbl, re.S):
                tds = dict()
                for cls, body in re.findall(r'<td[^>]*class="([^"]*)"[^>]*>(.*?)</td>(?=\s*(?:<td|$))', tr, re.S):
                    tds.setdefault(cls.split()[0], body)
                pc = next((v for k, v in tds.items() if k.startswith("cell_win_nomi")), None)
                if pc is not None:
                    prize = "・".join(text(x) for x in re.findall(r'<div class="(?:cellinner_win_nomi_j|win_nomi_name_small)">(.*?)</div>', pc)) or text(pc)
                if "cell_novel" not in tds: continue
                nov = tds["cell_novel"]
                ch = re.search(r'刊行時「(.*?)」に改題', nov, re.S)
                title = text(ch.group(1) if ch else re.sub(r'<div class="changetitle">.*', "", nov, flags=re.S)).strip("「」")
                author = text(re.split(r"<br>|<span", tds.get("cell_author", ""))[0])
                media = text(tds.get("cell_media", ""))
                m = re.search(r"(\d{4})年(\d{1,2})月", media)
                if not m or not prize or "候補" in prize: continue
                pub = f"{m.group(1)}-{int(m.group(2)):02d}"
                if pub < "2024-06": continue
                out.append({"award": f"第{rnd}回{name}〈{prize}〉", "author": author, "title": title, "pub": pub, "media": media.split("・", 1)[-1]})
    return out
if __name__ == "__main__":
    pages = sys.argv[1:] or sorted(set(re.findall(r'href="\.\./lightnovel/([a-z0-9]+\.htm)"', get(BASE + "menu/menu_lightnovel.htm"))))
    res = []
    for p in pages:
        r = parse(get(BASE + "lightnovel/" + p)); res += r
        print(p, len(r), "件"); time.sleep(2)
    if len(sys.argv) > 1:
        for r in res: print(r)
    else:
        if len(res) < 30: raise SystemExit(f"{len(res)}件しか取れませんでした")
        json.dump(res, open(ROOT / "data/prizes.json", "w"), ensure_ascii=False, indent=0)
