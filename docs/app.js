let D, tab = "rank";
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fmt = (n) => n == null ? "—" : Number(n).toLocaleString("ja-JP");
fetch("data.json?v=" + Date.now()).then(r => r.json()).then(d => {
  D = d;
  $("upd").textContent = "更新 " + d.updated;
  const months = [...new Set(d.books.map(b => b.d.slice(0, 7)))].sort().reverse();
  $("month").innerHTML = '<option value="">すべて</option>' + months.map(m => `<option value="${m}">${m.replace("-", "年")}月</option>`).join("");
  $("month").value = months[0] || "";
  const labels = Object.entries(d.books.reduce((a, b) => (a[b.l] = (a[b.l] || 0) + 1, a), {})).sort((a, b) => b[1] - a[1]);
  $("label").innerHTML += labels.map(([l, n]) => `<option>${esc(l)}</option>`).join("");
  render();
});
document.querySelectorAll("#tabs button").forEach(b => b.onclick = () => {
  document.querySelectorAll("#tabs button").forEach(x => x.classList.toggle("on", x === b));
  tab = b.dataset.tab; $("filters").hidden = tab !== "search"; render();
});
["month", "sort", "label", "award", "newonly"].forEach(id => $(id).onchange = render);
$("q").oninput = render;
$("close").onclick = () => $("series").close();

function val(b, k) {
  if (k === "max") return D.series[b.s].max;
  if (k === "d") return b.d;
  return b[k] ?? -1;
}
function render() {
  const m = $("month").value, k = $("sort").value, q = $("q").value.trim().toLowerCase();
  let xs = D.books.filter(b => !m || b.d.startsWith(m));
  if (tab === "new") xs = xs.filter(b => b.new);
  if (tab === "search") {
    if (q) xs = xs.filter(b => (b.t + " " + b.a + " " + b.i).toLowerCase().includes(q));
    if ($("label").value) xs = xs.filter(b => b.l === $("label").value);
    if ($("award").checked) xs = xs.filter(b => D.series[b.s].aw.length);
    if ($("newonly").checked) xs = xs.filter(b => b.new);
  }
  xs.sort((a, b) => k === "d" ? (a.d < b.d ? -1 : 1) : (val(b, k) - val(a, k)) || ((b.score || 0) - (a.score || 0)));
  const rated = xs.filter(b => b.ac != null || b.br != null).length;
  $("count").textContent = `${xs.length}冊（評価を取得済み ${rated}冊）`;
  $("list").innerHTML = xs.slice(0, 500).map((b, n) => row(b, n + 1)).join("");
}
function row(b, n) {
  const s = D.series[b.s];
  const tags = (b.new ? '<span class="tag nw">新シリーズ</span>' : "") + (s.aw.length ? `<span class="tag aw" title="${esc(s.aw.join(" "))}">受賞</span>` : "");
  return `<li><span class="rk">${n}</span><div>
  <div class="tt">${tags}<a data-s="${esc(b.s)}" onclick="openSeries(this.dataset.s)">${esc(b.t)}</a></div>
  <div class="meta">${esc(b.a)}${b.i ? "／" + esc(b.i) : ""}　${esc(b.l)}　<time>${b.d}</time></div>
  <div class="nums">
    <span>巻数 <b>${b.v ?? "—"}</b>／<b>${s.max}</b></span>
    <span>Amazon ${b.ac != null && b.asin ? `<a href="https://www.amazon.co.jp/dp/${b.asin}" target="_blank" rel="noopener">★<b>${b.ar ?? "—"}</b>（<b>${fmt(b.ac)}</b>件）</a>` : '<span class="na">未取得</span>'}</span>
    <span>読書メーター ${b.br != null ? `<a href="https://bookmeter.com/books/${b.bid}" target="_blank" rel="noopener">登録 <b>${fmt(b.br)}</b>・感想 <b>${fmt(b.bv)}</b>・評価 <b>${b.bp ?? "—"}</b>%</a>` : '<span class="na">未取得</span>'}</span>
  </div></div></li>`;
}
function openSeries(k) {
  const s = D.series[k], vs = D.books.filter(b => b.s === k).sort((a, b) => (a.v || 0) - (b.v || 0));
  $("sbody").innerHTML = `<h2>${esc(s.n)}</h2>
  <div class="meta">${esc(s.a)}　${esc(s.l)}</div>
  <p>既刊 <b class="num">${s.max}</b>巻（2025年以降の刊行から判定）　初出 <time>${s.f}</time></p>
  ${s.aw.length ? `<p>受賞歴：${s.aw.map(esc).join("<br>")}</p>` : ""}
  <table><tr><th>巻</th><th>タイトル</th><th>Amazon</th><th>読書メーター</th></tr>
  ${vs.map(b => `<tr><td class="num">${b.v ?? "—"}</td><td>${esc(b.t)}<br><time class="meta">${b.d}</time></td>
  <td class="num">${b.ac != null ? `★${b.ar ?? "—"}<br>${fmt(b.ac)}件` : "—"}</td>
  <td class="num">${b.br != null ? `登録${fmt(b.br)}<br>${b.bp ?? "—"}%` : "—"}</td></tr>`).join("")}</table>`;
  $("series").showModal();
}
