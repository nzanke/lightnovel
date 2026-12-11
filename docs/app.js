let D, view = "rank", sortKey = "score";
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

fetch("data.json?v=" + Date.now()).then(r => r.json()).then(d => {
  D = d;
  const months = [...new Set(d.books.map(b => b.d.slice(0, 7)))].sort().reverse();
  $("month").innerHTML = months.map(m => `<option value="${m}">${m.replace("-", "年")}月</option>`).join("");
  const labels = Object.entries(d.books.reduce((a, b) => (a[b.l] = (a[b.l] || 0) + 1, a), {})).sort((a, b) => b[1] - a[1]);
  $("label").innerHTML += labels.map(([l, n]) => `<option>${esc(l)}</option>`).join("");
  view = (location.hash || "#rank").slice(1);
  if (!["rank", "new", "search"].includes(view)) view = "rank";
  render();
});
document.querySelectorAll("#nav a").forEach(a => a.onclick = (e) => { view = a.dataset.v; });
window.onhashchange = () => { view = (location.hash || "#rank").slice(1); render(); };
document.querySelectorAll("#seg button").forEach(b => b.onclick = () => { sortKey = b.dataset.k; render(); });
["month", "label", "award", "newonly"].forEach(id => $(id).onchange = render);
$("q").oninput = render;
$("prev").onclick = () => stepMonth(1); $("next").onclick = () => stepMonth(-1);
function stepMonth(d) { const s = $("month"); const i = s.selectedIndex + d; if (i >= 0 && i < s.options.length) { s.selectedIndex = i; render(); } }
$("close").onclick = () => $("series").close();
$("series").onclick = (e) => { if (e.target === $("series")) $("series").close(); };

function val(b, k) { return k === "max" ? D.series[b.s].max : (b[k] ?? -1); }
function render() {
  document.querySelectorAll("#nav a").forEach(a => a.classList.toggle("on", a.dataset.v === view));
  document.querySelectorAll("#seg button").forEach(b => b.classList.toggle("on", b.dataset.k === sortKey));
  $("filters").hidden = view !== "search";
  const m = $("month").value, si = $("month").selectedIndex;
  $("prev").disabled = si >= $("month").options.length - 1; $("next").disabled = si <= 0;
  const [y, mo] = m.split("-");
  $("dday").innerHTML = `<span>${y}</span>${+mo}月<small>発売</small>`;
  const all = D.books.filter(b => b.d.startsWith(m));
  let xs = all;
  if (view === "new") xs = xs.filter(b => b.new);
  if (view === "search") {
    const q = $("q").value.trim().toLowerCase();
    if (q) xs = xs.filter(b => (b.t + " " + b.a + " " + b.i).toLowerCase().includes(q));
    if ($("label").value) xs = xs.filter(b => b.l === $("label").value);
    if ($("award").checked) xs = xs.filter(b => D.series[b.s].aw.length);
    if ($("newonly").checked) xs = xs.filter(b => b.new);
  }
  xs = [...xs].sort((a, b) => (val(b, sortKey) - val(a, sortKey)) || ((b.score || 0) - (a.score || 0)));
  kpi(all, m); moves(all);
  const maxPt = Math.max(1, ...xs.map(b => b.score || 0));
  heatTable = mkHeat(all);
  $("list").innerHTML = xs.slice(0, 300).map((b, n) => row(b, n + 1, maxPt)).join("") || `<tr><td colspan="5" class="empty">該当する本がありません</td></tr>`;
  const rated = all.filter(b => b.ac != null).length, bm = all.filter(b => b.br != null).length;
  $("count").textContent = `${xs.length}冊を表示（${xs.length > 300 ? "上位300冊まで。" : ""}この月の評価取得：Amazon ${rated}冊・読書メーター ${bm}冊／${all.length}冊）　更新 ${D.updated}`;
}
function kpi(all, m) {
  const top = [...all].sort((a, b) => (b.score || 0) - (a.score || 0))[0];
  const nw = all.filter(b => b.new).length, aw = all.filter(b => b.aw).length;
  $("kpi").innerHTML = `<div><small>この月の注目度1位</small><b class="kt" onclick="openSeries('${top ? esc(top.s) : ""}')">${top ? esc(D.series[top.s].n) : "—"}</b></div>
  <div><small>刊行</small><b>${all.length}<em>冊</em></b></div>
  <div><small>新シリーズ</small><b>${nw}<em>作</em></b></div>
  <div><small>受賞作</small><b>${aw}<em>作</em></b></div>`;
}
function moves(all) {
  const by = (f, k) => [...all].filter(f).sort((a, b) => (b[k] || 0) - (a[k] || 0)).slice(0, 4);
  const chip = (b, em) => `<span class="mv-i" onclick="openSeries('${esc(b.s)}')">${esc(D.series[b.s].n)}<em>${em}</em></span>`;
  const nw = by(b => b.new && b.score, "score"), aw = by(b => b.aw, "score"), hi = by(b => (b.ac || 0) >= 10 && b.ar, "ar");
  $("moves").innerHTML =
    (nw.length ? `<div class="mv"><span class="mv-h new">注目の新シリーズ</span>${nw.map(b => chip(b, b.score + "Pt")).join("")}</div>` : "") +
    (aw.length ? `<div class="mv"><span class="mv-h solo">受賞作</span>${aw.map(b => chip(b, b.aw.replace(/^\[|\]$/g, "").replace(/＜.*/, ""))).join("")}</div>` : "") +
    (hi.length ? `<div class="mv"><span class="mv-h up">Amazon高評価</span>${hi.map(b => chip(b, "★" + b.ar)).join("")}</div>` : "");
}
let heatTable = {};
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
function row(b, n, maxPt) {
  const s = D.series[b.s];
  const rk = n <= 3 ? `<span class="md md${n}">${n}</span>` : n;
  const tags = (b.new ? '<span class="tg nw">新シリーズ</span>' : `<span class="tg vo">${b.v ?? "—"}巻／既刊${s.max}</span>`) + (s.aw.length ? '<span class="tg aw">受賞</span>' : "");
  const ha = heat("ac", b.ac), hb = heat("br", b.br), hp = heat("score", b.score);
  const amz = b.ac != null ? `<td class="g-c${ha && ha < 3 ? " h" + ha : ""}">${fmt(b.ac)}<small>★${b.ar ?? "—"}</small></td>` : `<td class="g-c na">—</td>`;
  const bmt = b.br != null ? `<td class="g-c${hb && hb < 3 ? " h" + hb : ""}">${fmt(b.br)}<small>${b.bp != null ? b.bp + "%" : "—"}</small></td>` : `<td class="g-c na">—</td>`;
  return `<tr><td class="g-n">${rk}</td>
  <td class="g-t" onclick="openSeries('${esc(b.s)}')"><div class="row">${cover(b)}<div class="tx"><b>${esc(b.t)}</b><small>${tags}${esc(b.a)}　${esc(b.l)}</small></div></div></td>
  ${amz}${bmt}<td class="g-p"><span class="pt${hp ? " h" + hp : ""}">${b.score || "—"}</span><u class="h${hp}" style="width:${Math.round((b.score || 0) / maxPt * 100)}%"></u></td></tr>`;
}
function openSeries(k) {
  if (!k) return;
  const s = D.series[k], vs = D.books.filter(b => b.s === k).sort((a, b) => (a.v || 0) - (b.v || 0));
  const f = vs[vs.length - 1];
  $("sbody").innerHTML = `<div class="w-hero">${cover(f)}<div class="w-name"><h2>${esc(s.n)}</h2><span>${esc(s.a)}　${esc(s.l)}</span><span>初出 ${s.f}（2025年以降の刊行から判定）</span></div></div>
  <div class="kpi"><div><small>既刊</small><b>${s.max}<em>巻</em></b></div>
  <div><small>Amazon評価数</small><b>${vs.some(b => b.ac != null) ? fmt(vs.reduce((a, b) => a + (b.ac || 0), 0)) + "<em>件</em>" : "—"}</b></div>
  <div><small>読書メーター登録</small><b>${vs.some(b => b.br != null) ? fmt(vs.reduce((a, b) => a + (b.br || 0), 0)) : "—"}</b></div>
  <div><small>受賞</small><b>${s.aw.length ? "あり" : "—"}</b></div></div>
  ${s.aw.length ? `<div class="aw-list">${s.aw.map(esc).join("<br>")}</div>` : ""}
  <div class="gwrap"><table class="g w-tbl"><thead><tr><th class="g-n">巻</th><th class="g-t">タイトル</th><th class="g-c">Amazon</th><th class="g-c">読メ</th></tr></thead><tbody>
  ${vs.map(b => `<tr><td class="g-n">${b.v ?? "—"}</td><td class="g-t" style="cursor:default"><div class="tx"><b>${esc(b.t)}</b><small>${b.d}　<a href="https://www.amazon.co.jp/dp/${b.asin}" target="_blank" rel="noopener">Amazon</a>${b.bid ? `　<a href="https://bookmeter.com/books/${b.bid}" target="_blank" rel="noopener">読書メーター</a>` : ""}</small></div></td>
  ${b.ac != null ? `<td class="g-c">${fmt(b.ac)}<small>★${b.ar ?? "—"}</small></td>` : '<td class="g-c na">—</td>'}
  ${b.br != null ? `<td class="g-c">${fmt(b.br)}<small>${b.bp ?? "—"}%</small></td>` : '<td class="g-c na">—</td>'}</tr>`).join("")}
  </tbody></table></div>`;
  $("series").showModal();
}
