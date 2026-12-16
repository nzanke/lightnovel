let D, view = "rank", sortKey = "score", sortDir = -1;
let period = null, perMode = "month", perYear = null;
let showImg = false, wrapT = false;
wrapT = true;  // タイトル全表示を標準にする（オフにした人だけオフのまま）
try { wrapT = localStorage.getItem("ln-wrap2") !== "0"; } catch (e) {}
try { showImg = localStorage.getItem("ln-img") === "1"; } catch (e) {}
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fmt = (n) => n == null ? "—" : Number(n).toLocaleString("ja-JP");
// 表紙：国立国会図書館サーチ → なければ Amazon → なければ空
const cover = (b) => `<img class="cv" loading="lazy" alt="" src="https://ndlsearch.ndl.go.jp/thumbnail/${b.isbn}.jpg" data-asin="${b.asin}" onerror="cvErr(this)">`;
function cvErr(img) {
  if (img.dataset.asin && !img.dataset.tried) { img.dataset.tried = 1; img.src = `https://images-na.ssl-images-amazon.com/images/P/${img.dataset.asin}.09.MZZZZZZZ.jpg`; }
  else img.classList.add("none");
}
// Amazonの書影は存在しないとき1×1の画像を返すので、小さすぎる画像は空扱い
document.addEventListener("load", (e) => { const t = e.target; if (t.classList && t.classList.contains("cv") && t.naturalWidth < 10) cvErr(t); }, true);

// 月の一覧を読み、選んだ月のファイルだけを読む
let IDX;
fetch("data/index.json?v=" + Date.now()).then(r => r.json()).then(idx => {
  IDX = idx;
  perYear = +idx.months[0].slice(0, 4);
  // 最初は一般（文庫・単行本）を外した状態
  $("cats").innerHTML = idx.cats.map(c => `<button class="cat${c.startsWith("一般") ? "" : " on"}" data-c="${c}">${c}</button>`).join("");
  document.querySelectorAll("#cats .cat").forEach(b => b.onclick = () => { b.classList.toggle("on"); render(); });
  view = (location.hash || "#rank").slice(1);
  if (!["rank", "new", "early", "debut"].includes(view)) view = "rank";
  setPeriod(idx.months[0], idx.months[0]);
});
const monthCache = {};
const ymAdd = (m, k) => { let [y, mo] = m.split("-").map(Number); mo += k; y += Math.floor((mo - 1) / 12); mo = (mo - 1) % 12 + 1; return `${y}-${String(mo).padStart(2, "0")}`; };
const ymLabel = (m) => `${m.slice(0, 4)}年${+m.slice(5)}月`;
function perLabel() {
  if (!period) return "期間";
  const {from, to} = period;
  if (from === to) return `${from.slice(2, 4)}年${+from.slice(5)}月`;  // 期間ボタンは幅を取らないよう年を2桁にする
  if (from.slice(5) === "01" && to.slice(5) === "12" && from.slice(0, 4) === to.slice(0, 4)) return `${from.slice(2, 4)}年`;
  return from.slice(0, 4) === to.slice(0, 4)
    ? `${from.slice(2, 4)}年${+from.slice(5)}〜${+to.slice(5)}月`
    : `${from.slice(2, 4)}年${+from.slice(5)}月〜${to.slice(2, 4)}年${+to.slice(5)}月`;
}
async function setPeriod(from, to) {
  if (from > to) [from, to] = [to, from];
  period = {from, to};
  $("perlabel").textContent = perLabel();
  const months = IDX.months.filter(m => m >= from && m <= to);
  const need = months.filter(m => !monthCache[m]);
  if (need.length) $("list").innerHTML = '<tr><td colspan="11" class="empty">読み込み中…</td></tr>';
  await Promise.all(need.map(async m => monthCache[m] = await (await fetch(`data/${m}.json?v=` + encodeURIComponent(IDX.updated))).json()));
  const books = [], series = {};
  for (const m of months) { books.push(...monthCache[m].books); Object.assign(series, monthCache[m].series); }
  D = {books, series, cats: IDX.cats, updated: IDX.updated};
  // レーベルの選択肢はその月の本から作る（選んでいたレーベルは残す）
  const keep = $("label").value;
  const labels = Object.entries(D.books.reduce((a, b) => (a[b.l] = (a[b.l] || 0) + 1, a), {})).sort((a, b) => b[1] - a[1]);
  $("label").innerHTML = '<option value="">すべてのレーベル</option>' + labels.map(([l]) => `<option>${esc(l)}</option>`).join("");
  if (labels.some(([l]) => l === keep)) $("label").value = keep;
  render();
}
document.querySelectorAll("#nav a").forEach(a => a.onclick = (e) => { view = a.dataset.v; });
window.onhashchange = () => { view = (location.hash || "#rank").slice(1); render(); };
const TEXTKEYS = ["t", "a", "f", "g"];
document.querySelectorAll("th.so").forEach(th => {
  th.insertAdjacentHTML("beforeend", '<i class="sic">⇅</i>');
  th.onclick = () => {
    const k = th.dataset.k;
    if (sortKey === k) sortDir = -sortDir; else { sortKey = k; sortDir = TEXTKEYS.includes(k) ? 1 : -1; }
    render();
  };
});
["label", "award", "newonly", "noweb"].forEach(id => $(id).onchange = render);

$("q").oninput = render;
// タイトルを折り返して全部見せるか（表・画像表示とも）。ページを開き直しても覚えておく
function applyWrap() { document.body.classList.toggle("wrapt", wrapT); $("wbtn").classList.toggle("act", wrapT); $("wbtn").setAttribute("aria-pressed", wrapT); markV(); }
// 「表示方法」ボタン：押すと選択肢の窓を開く。どちらかがオンのときはボタンを黒くする
function markV() { $("vbtn").classList.toggle("act", showImg || !wrapT); }  // 標準（全表示オン・ギャラリーオフ）から変えたときだけ黒くする
function closeV() { $("vpanel").hidden = true; $("vbtn").setAttribute("aria-expanded", "false"); }
$("vbtn").onclick = e => { e.stopPropagation(); const open = $("vpanel").hidden; $("vpanel").hidden = !open; $("vbtn").setAttribute("aria-expanded", open); };
$("vpanel").onclick = e => e.stopPropagation();
document.addEventListener("click", closeV);
document.addEventListener("keydown", e => { if (e.key === "Escape") closeV(); });
$("wbtn").onclick = () => { wrapT = !wrapT; try { localStorage.setItem("ln-wrap2", wrapT ? "1" : "0"); } catch (e) {} applyWrap(); };
applyWrap();
$("ibtn").onclick = () => { showImg = !showImg; try { localStorage.setItem("ln-img", showImg ? "1" : "0"); } catch (e) {} render(); };
$("fbtn").onclick = () => { const f = $("filters"); f.hidden = !f.hidden; $("fbtn").setAttribute("aria-expanded", !f.hidden); };
$("freset").onclick = () => { $("q").value = ""; $("label").value = ""; document.querySelectorAll("#cats .cat").forEach(b => b.classList.toggle("on", !b.dataset.c.startsWith("一般"))); $("award").checked = $("newonly").checked = $("noweb").checked = false; render(); };
$("prev").onclick = () => stepPeriod(-1); $("next").onclick = () => stepPeriod(1);
function stepPeriod(d) {
  if (!period) return;
  const len = (period.to.slice(0, 4) - period.from.slice(0, 4)) * 12 + (period.to.slice(5) - period.from.slice(5)) + 1;
  const from = ymAdd(period.from, d * len), to = ymAdd(period.to, d * len);
  const lo = IDX.months[IDX.months.length - 1], hi = IDX.months[0];
  if (to < lo || from > hi) return;
  setPeriod(from < lo ? lo : from, to > hi ? hi : to);
}
// ── 期間パネル ──
$("pbtn2").onclick = (e) => { e.stopPropagation(); const p = $("perpanel"); p.hidden = !p.hidden; $("pbtn2").setAttribute("aria-expanded", !p.hidden); if (!p.hidden) drawPerPanel(); };
document.addEventListener("click", (e) => { if (!$("perpanel").hidden && !e.target.closest(".dctl")) { $("perpanel").hidden = true; $("pbtn2").setAttribute("aria-expanded", "false"); } });
document.querySelectorAll(".perseg button").forEach(b => b.onclick = () => { perMode = b.dataset.mode; drawPerPanel(); });
function closePer() { $("perpanel").hidden = true; $("pbtn2").setAttribute("aria-expanded", "false"); }
function drawPerPanel() {
  document.querySelectorAll(".perseg button").forEach(b => b.classList.toggle("on", b.dataset.mode === perMode));
  const hi = IDX.months[0], lo = IDX.months[IDX.months.length - 1], y = +hi.slice(0, 4);
  const presets = [["最新月", hi, hi], ["直近3か月", ymAdd(hi, -2), hi], ["直近6か月", ymAdd(hi, -5), hi], ["今年", `${y}-01`, hi], ["昨年", `${y - 1}-01`, `${y - 1}-12`], ["全期間", lo, hi]];
  $("perpresets").innerHTML = presets.map(([n, f, t], i) => `<button data-i="${i}" class="${period && period.from === f && period.to === t ? "on" : ""}">${n}</button>`).join("");
  $("perpresets").querySelectorAll("button").forEach(b => b.onclick = () => { const [, f, t] = presets[b.dataset.i]; closePer(); setPeriod(f < lo ? lo : f, t > hi ? hi : t); });
  const body = $("perbody");
  if (perMode === "month") {
    const years = [...new Set(IDX.months.map(m => +m.slice(0, 4)))];
    body.innerHTML = `<div class="peryear"><button id="pyPrev" ${perYear <= Math.min(...years) ? "disabled" : ""}>‹</button><b>${perYear}年</b><button id="pyNext" ${perYear >= Math.max(...years) ? "disabled" : ""}>›</button></div>
      <div class="permonths">${Array.from({length: 12}, (_, i) => { const m = `${perYear}-${String(i + 1).padStart(2, "0")}`; const ok = IDX.months.includes(m);
        return `<button data-m="${m}" ${ok ? "" : "disabled"} class="${period && period.from === m && period.to === m ? "on" : ""}">${i + 1}月</button>`; }).join("")}</div>`;
    $("pyPrev").onclick = () => { perYear--; drawPerPanel(); };
    $("pyNext").onclick = () => { perYear++; drawPerPanel(); };
    body.querySelectorAll(".permonths button").forEach(b => b.onclick = () => { closePer(); setPeriod(b.dataset.m, b.dataset.m); });
  } else if (perMode === "year") {
    const years = [...new Set(IDX.months.map(m => +m.slice(0, 4)))];
    body.innerHTML = `<div class="peryears">${years.map(yy => `<button data-y="${yy}" class="${period && period.from === `${yy}-01` && period.to === `${yy}-12` ? "on" : ""}">${yy}年</button>`).join("")}</div>`;
    body.querySelectorAll("button").forEach(b => b.onclick = () => { const yy = b.dataset.y; closePer(); setPeriod(`${yy}-01` < lo ? lo : `${yy}-01`, `${yy}-12` > hi ? hi : `${yy}-12`); });
  } else {
    const opts = (sel) => IDX.months.map(m => `<option value="${m}" ${m === sel ? "selected" : ""}>${ymLabel(m)}</option>`).join("");
    body.innerHTML = `<div class="perrange"><select id="perFrom">${opts(period.from)}</select><span>〜</span><select id="perTo">${opts(period.to)}</select></div>
      <button id="perApply" class="perapply">この期間で表示</button>`;
    $("perApply").onclick = () => { closePer(); setPeriod($("perFrom").value, $("perTo").value); };
  }
}
$("close").onclick = () => $("series").close();
$("series").onclick = (e) => { if (e.target === $("series")) $("series").close(); };

const gen = (b) => (b.c || "").startsWith("一般") ? "一般" : "ラノベ";
function val(b, k) {
  if (k === "g") return gen(b);
  if (k === "v") return b.new ? 1 : b.sh ? 0.5 : (b.v ?? 0);
  if (k === "t") return b.t; if (k === "a") return b.a; if (k === "f") return b.f;
  return b[k] ?? -1;
}
function cmp(a, b) {
  const x = val(a, sortKey), y = val(b, sortKey);
  const d = typeof x === "string" ? x.localeCompare(y, "ja") : x - y;
  return d * sortDir || ((b.score || 0) - (a.score || 0));
}
let wasMobile = matchMedia("(max-width:520px)").matches;
addEventListener("resize", () => { const m = matchMedia("(max-width:520px)").matches; if (m !== wasMobile) { wasMobile = m; if (D) render(); } });
function render() {
  const mobile = matchMedia("(max-width:520px)").matches;
  document.querySelector('th[data-k="bv"]').style.display = mobile ? "none" : "";
  document.querySelector("col.c-bv").style.display = mobile ? "none" : "";
  $("bmhead").colSpan = mobile ? 1 : 2;
  document.querySelectorAll("#nav a").forEach(a => a.classList.toggle("on", a.dataset.v === view));
  document.querySelectorAll("th.so").forEach(th => {
    const on = th.dataset.k === sortKey; th.classList.toggle("on", on);
    th.querySelector(".sic").textContent = on ? (sortDir < 0 ? "↓" : "↑") : "⇅";
  });
  const lo = IDX.months[IDX.months.length - 1], hi = IDX.months[0];
  $("prev").disabled = !period || period.from <= lo; $("next").disabled = !period || period.to >= hi;

  const all = D.books;
  let xs = all;
  if (view === "new") xs = xs.filter(b => b.new);
  if (view === "debut") xs = xs.filter(b => b.db);
  if (view === "early") xs = xs.filter(b => b.new || (b.v != null && b.v <= 3));
  const q = $("q").value.trim().toLowerCase();
  if (q) xs = xs.filter(b => (b.t + " " + b.a + " " + b.i).toLowerCase().includes(q));
  const cs = [...document.querySelectorAll("#cats .cat.on")].map(b => b.dataset.c);
  if (cs.length) xs = xs.filter(b => cs.includes(b.c));
  if ($("label").value) xs = xs.filter(b => b.l === $("label").value);
  if ($("award").checked) xs = xs.filter(b => D.series[b.s].aw.length);
  if ($("newonly").checked) xs = xs.filter(b => b.new);
  if ($("noweb").checked) xs = xs.filter(b => !(b.web ?? (b.kk || b.nr)));
  const isDefaultCats = cs.length === D.cats.filter(c => !c.startsWith("一般")).length && cs.every(c => !c.startsWith("一般"));
  const nf = [!isDefaultCats, q, $("label").value, $("award").checked, $("newonly").checked, $("noweb").checked].filter(Boolean).length;
  $("fcount").textContent = nf ? nf : ""; $("fbtn").classList.toggle("act", nf > 0);
  xs = [...xs].sort(cmp);
  const maxPt = Math.max(1, ...xs.map(b => b.score || 0));
  heatTable = mkHeat(all);
  $("ibtn").classList.toggle("act", showImg); $("ibtn").setAttribute("aria-pressed", showImg); markV();
  document.body.classList.toggle("noimg", !showImg);
  document.querySelector(".gwrap").hidden = showImg; $("gal").hidden = !showImg;
  curXs = xs; curMaxPt = maxPt; shown = 0;
  $("list").innerHTML = ""; $("gal").innerHTML = "";
  if (!xs.length) { const e = '<p class="empty">該当する本がありません</p>';
    if (showImg) $("gal").innerHTML = e; else $("list").innerHTML = `<tr><td colspan="11" class="empty">該当する本がありません</td></tr>`; }
  drawMore();
  $("dday").innerHTML = `<i class="dstat">刊行 <b>${D.books.length}</b>冊・新シリーズ <b>${D.books.filter(b => b.new).length}</b>作・現在 <b>${xs.length}</b>冊を表示</i>`;
  const rated = all.filter(b => b.ac != null).length, bm = all.filter(b => b.br != null).length;
  $("count").textContent = `この期間の評価取得：Amazon ${rated}冊・読書メーター ${bm}冊／${all.length}冊　更新 ${D.updated}`;
}
let heatTable = {}, curXs = [], curMaxPt = 1, shown = 0;
function drawMore() {
  const next = curXs.slice(shown, shown + 100);
  if (!next.length) { $("more").textContent = ""; return; }
  const html = next.map((b, i) => showImg ? card(b, shown + i + 1) : row(b, shown + i + 1, curMaxPt)).join("");
  (showImg ? $("gal") : $("list")).insertAdjacentHTML("beforeend", html);
  shown += next.length;
  $("more").textContent = shown < curXs.length ? `残り${curXs.length - shown}冊（スクロールで表示）` : "";
}
new IntersectionObserver(es => { if (es[0].isIntersecting) drawMore(); }, {rootMargin: "600px"}).observe($("more"));
function mkHeat(all) {
  const h = {};
  for (const k of ["score", "ac", "br"]) {
    const v = all.map(b => b[k] || 0).filter(x => x > 0).sort((a, b) => b - a);
    const at = (p) => v[Math.max(0, Math.ceil(v.length * p) - 1)] ?? Infinity;
    h[k] = [at(.03), at(.10), at(.25)];
  }
  return h;
}
function heat(k, x) { const t = heatTable[k]; if (!x || !t) return 0; return x >= t[0] ? 1 : x >= t[1] ? 2 : x >= t[2] ? 3 : 0; }
const AMZ = b => `https://www.amazon.co.jp/dp/${b.asin}`, BM = b => b.bid ? `https://bookmeter.com/books/${b.bid}` : `https://bookmeter.com/b/${b.bam || b.asin}`;
const lk = (u, t) => `<a class="nl" href="${u}" target="_blank" rel="noopener" onclick="event.stopPropagation()">${t}</a>`;
function row(b, n, maxPt) {
  const s = D.series[b.s];
  const rk = n;
  const ic = s.aw.length ? `<span class="ics"><i class="ic aw" title="${esc(s.aw.join(" "))}">賞</i></span>` : "";
  const vol = b.new ? '<td class="g-v nw" title="新シリーズ">新</td>' : b.sh ? '<td class="g-v" title="短編集">短</td>' : `<td class="g-v">${b.v ?? "他"}</td>`;
  const ha = heat("ac", b.ac), hb = heat("br", b.br), hp = heat("score", b.score);
  const amz = b.ac != null ? `<td class="g-c${ha && ha < 3 ? " h" + ha : ""}">${lk(AMZ(b), fmt(b.ac))}</td><td class="g-s">${lk(AMZ(b), b.ar != null ? b.ar.toFixed(1) : "—")}</td>` : `<td class="g-c na">—</td><td class="g-s na">—</td>`;
  const bv = matchMedia("(max-width:520px)").matches ? "" : (b.br != null ? `<td class="g-c bv">${lk(BM(b), fmt(b.bv ?? 0))}</td>` : '<td class="g-c bv na">—</td>');
  const bmt = bv + (b.br != null ? `<td class="g-c${hb && hb < 3 ? " h" + hb : ""}">${lk(BM(b), fmt(b.br))}</td>` : '<td class="g-c na">—</td>');
  return `<tr><td class="g-n">${rk}</td>
  <td class="g-t" onclick="openSeries('${esc(b.s)}')"><div class="row">${ic}${cover(b)}<b>${esc(b.t)}</b></div></td>${vol}<td class="g-a" title="${esc(b.a)}" onclick="openAuthor('${esc(b.ak)}')">${esc(b.a.split(/[\s　]+(原作|原案|キャラクター原案)/)[0])}</td>
  ${amz}${bmt}<td class="g-p"><span class="pt${hp ? " h" + hp : ""}">${b.score || "—"}</span></td><td class="g-f"><span class="lg">${b.f === "文" ? "文庫" : "単行本"}</span><span class="sh">${b.f}</span></td><td class="g-g"><span class="lg">${gen(b)}</span><span class="sh">${gen(b)[0]}</span></td></tr>`;
}
function icons(b, s) {
  return `<span class="ics">`
    + (s.aw.length ? `<i class="ic aw" title="${esc(s.aw.join(" "))}">賞</i>` : "") + "</span>";
}
function card(b, n) {
  const s = D.series[b.s], hp = heat("score", b.score);
  return `<div class="gc" onclick="openSeries('${esc(b.s)}')">
  <div class="gimg">${cover(b)}<span class="grk">${n}</span><span class="pt${hp ? " h" + hp : ""}">${b.score || "—"}</span></div>
  <div class="gtx">${icons(b, s)}<b>${esc(b.t)}${b.new ? '<em class="vol nw">新</em>' : b.sh ? '<em class="vol">短編集</em>' : b.v != null ? `<em class="vol">${b.v}巻</em>` : '<em class="vol">他</em>'}</b><small class="au" onclick="event.stopPropagation();openAuthor('${esc(b.ak)}')">${esc(b.a.split(/[\s　]+(原作|原案|キャラクター原案)/)[0])}</small>
  <small class="gn">${b.f === "文" ? "文庫" : "単行本"}・${gen(b)}　Amazon ${b.ac != null ? lk(AMZ(b), fmt(b.ac) + "・★" + (b.ar ?? "—")) : "—"}　読メ ${b.br != null ? lk(BM(b), fmt(b.br)) : "—"}</small></div></div>`;
}
function openSeries(k) {
  if (!k) return;
  const s = D.series[k], vs = D.books.filter(b => b.s === k).sort((a, b) => (a.v ?? 999) - (b.v ?? 999) || a.d.localeCompare(b.d));
  const f = vs[vs.length - 1];
  $("sbody").innerHTML = `<div class="w-hero">${cover(f)}<div class="w-name"><h2>${esc(s.n)}</h2><span><a class="au" onclick="openAuthor('${esc(f.ak)}')">${esc(s.a)}</a>　${esc(s.l)}</span><span>初出 ${s.f}（2025年以降の刊行から判定）</span></div></div>
  <div class="kpi"><div><small>既刊</small><b>${s.max}<em>巻</em></b></div>
  <div><small>Amazon評価数</small><b>${vs.some(b => b.ac != null) ? fmt(vs.reduce((a, b) => a + (b.ac || 0), 0)) + "<em>件</em>" : "—"}</b></div>
  <div><small>読書メーター登録</small><b>${vs.some(b => b.br != null) ? fmt(vs.reduce((a, b) => a + (b.br || 0), 0)) : "—"}</b></div>
  <div><small>受賞</small><b>${s.aw.length ? "あり" : "—"}</b></div></div>
  ${s.aw.length ? `<div class="aw-list">${s.aw.map(esc).join("<br>")}</div>` : ""}
  <div class="gwrap"><table class="g w-tbl"><thead><tr><th class="g-n">巻</th><th class="g-t">タイトル</th><th class="g-c">Amazon</th><th class="g-c">読メ</th></tr></thead><tbody>
  ${vs.map(b => `<tr><td class="g-n">${b.v ?? "他"}</td><td class="g-t" style="cursor:default"><div class="tx"><b>${esc(b.t)}</b><small>${b.d}　<a href="https://www.amazon.co.jp/dp/${b.asin}" target="_blank" rel="noopener">Amazon</a>${b.bid ? `　<a href="https://bookmeter.com/books/${b.bid}" target="_blank" rel="noopener">読書メーター</a>` : ""}</small></div></td>
  ${b.ac != null ? `<td class="g-c">${lk(AMZ(b), fmt(b.ac))}<small>★${b.ar ?? "—"}</small></td>` : '<td class="g-c na">—</td>'}
  ${b.br != null ? `<td class="g-c">${lk(BM(b), fmt(b.br))}<small>${b.bp ?? "—"}%</small></td>` : '<td class="g-c na">—</td>'}</tr>`).join("")}
  </tbody></table></div>`;
  $("series").showModal();
}

// 著者の受賞歴と作品履歴（1975年からの記録。著者を押したときだけ読む）
let AU = null;
async function openAuthor(k) {
  if (!k) return;
  if (!AU) AU = await (await fetch("data/authors.json?v=" + encodeURIComponent(IDX.updated))).json();
  const a = AU[k];
  if (!a) return;
  const ws = [...a.s].sort((x, y) => y[2].localeCompare(x[2]));
  const n = ws.reduce((t, w) => t + w[4], 0);
  $("sbody").innerHTML = `<div class="w-name"><h2>${esc(a.n.split(/[\s　]+(原作|原案|キャラクター原案|イラスト)/)[0])}</h2><span>作品 ${ws.length}シリーズ・${n}冊（1975年以降、ラノベの杜の記録から）</span></div>
  <h3 class="a-h">受賞歴</h3>${a.aw.length ? `<div class="aw-list">${a.aw.map(esc).join("<br>")}</div>` : '<p class="a-none">記録なし</p>'}
  <h3 class="a-h">作品履歴</h3>
  <div class="gwrap"><table class="g w-tbl"><thead><tr><th class="g-d">初出</th><th class="g-t">シリーズ</th><th class="g-n">冊数</th></tr></thead><tbody>
  ${ws.map(w => `<tr><td class="g-d">${w[2].replace("-", ".")}</td><td class="g-t" style="cursor:default"><div class="tx"><b>${esc(w[0])}</b><small>${esc(w[1])}${w[3] !== w[2] ? `　最新 ${w[3].replace("-", ".")}` : ""}</small></div></td><td class="g-n">${w[4]}</td></tr>`).join("")}
  </tbody></table></div>`;
  $("series").showModal();
}
