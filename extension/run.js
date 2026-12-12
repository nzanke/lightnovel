// Amazon と読書メーターの評価を取得して GitHub に保存する
// Amazon：ISBN-10 で直接 → だめなら ISBN-13 で検索して紙の本の商品番号（ASIN）を取って開く
// 読書メーター：ISBN-10 → 商品番号 → （それでもだめなら GitHub 側で書名検索）
const REPO = "nzanke/lightnovel";
const mode = new URLSearchParams(location.search).get("mode") || "test";   // test / full / auto / retry
const st = (s) => document.getElementById("st").textContent = s;
const log = (s) => { const el = document.getElementById("log"); el.textContent = s + "\n" + el.textContent.slice(0, 30000); };
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
function isbn10(i) { const b = i.slice(3, 12); let s = 0; for (let k = 0; k < 9; k++) s += (10 - k) * +b[k]; const c = (11 - s % 11) % 11; return b + (c === 10 ? "X" : c); }
function b64(s) { const bytes = new TextEncoder().encode(s); let bin = ""; for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000)); return btoa(bin); }
function unb64(s) { return new TextDecoder().decode(Uint8Array.from(atob(s.replace(/\n/g, "")), c => c.charCodeAt(0))); }
// 読み取る前に、ページ内のスクリプトと埋め込みの命令（onclick など）を取り除く（Chrome の安全の警告を出さないため）
const inert = (h) => h.replace(/<script[\s\S]*?<\/script>/gi, "").replace(/\son[a-z]+\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)/gi, "").replace(/javascript:/gi, "");
const parse = (h) => new DOMParser().parseFromString(inert(h), "text/html");
const isCaptcha = (h) => /captcha|validateCaptcha/i.test(h) && !/productTitle|s-result-item/.test(h);

// Amazon の商品ページを読む
async function amazonPage(asin) {
  const res = await fetch(`https://www.amazon.co.jp/dp/${asin}`, {credentials: "include"});
  const h = await res.text();
  if (isCaptcha(h)) return {captcha: true};
  if (res.status === 404 || !/productTitle/.test(h)) return {missing: true};
  const avg = h.match(/acrPopover[\s\S]{0,600}?5つ星のうち\s*([\d.]+)/) || h.match(/5つ星のうち\s*([\d.]+)/);
  const cnt = h.match(/id="acrCustomerReviewText"[^>]*>\s*[(（]?([\d,]+)/);
  const title = (h.match(/id="productTitle"[^>]*>\s*([^<]+)/) || [])[1];
  // 紙の本のページには「ISBN-13」の行がある。ない場合（Kindle版など）は、形式ボタンから紙の本（文庫・単行本など）の番号を探す
  const paper = /ISBN-13/.test(h);
  let paperAsin = null;
  if (!paper) {
    // 形式ボタンごとに区切って読む（隣のボタンのリンクを取り違えないように）
    const parts = h.split(/(?=id="tmm-grid-swatch-)/).slice(1);
    for (const part of parts) {
      const kind = (part.match(/^id="tmm-grid-swatch-([A-Z_]+)"/) || [])[1] || "";
      const m = part.slice(0, 3000).match(/href="[^"]*\/dp\/([A-Z0-9]{10})/);
      if (m && !/KINDLE|AUDIO|AUDIBLE|DIGITAL/.test(kind)) { paperAsin = m[1]; break; }
    }
  }
  return {rating: avg ? +avg[1] : null, count: cnt ? +cnt[1].replace(/,/g, "") : 0, title: title && title.trim().slice(0, 50), paper, paperAsin};
}
// ISBN-13 で検索して、紙の本の商品番号を取る
async function amazonSearch(isbn) {
  const res = await fetch(`https://www.amazon.co.jp/s?k=${isbn}&i=stripbooks`, {credentials: "include"});
  const h = await res.text();
  if (isCaptcha(h)) return {captcha: true};
  const doc = parse(h);
  const card = doc.querySelector('[data-component-type="s-search-result"][data-asin]:not([data-asin=""])');
  if (!card) return {};
  // 形式のリンク（文庫・単行本・新書・ペーパーバック）に付いた番号を使う。枠全体の番号はKindle版のことがある
  const link = [...card.querySelectorAll("a[href*='/dp/']")].find(a => /^(文庫|単行本|新書|ペーパーバック|大型本|コミック)/.test((a.textContent || "").trim()));
  const m = link && (link.getAttribute("href") || "").match(/\/dp\/([A-Z0-9]{10})/);
  if (m) return {asin: m[1]};
  // 形式のリンクがない枠は、Kindle版の表記がなければ枠の番号を使う
  return /Kindle版/.test(card.textContent || "") ? {} : {asin: card.getAttribute("data-asin")};
}
// 読書メーターの本のページ（/b/番号 は本のページへ転送される。/books/数字 は本のページそのもの）
async function bookmeter(code, byId) {
  const res = await fetch(byId ? `https://bookmeter.com/books/${code}` : `https://bookmeter.com/b/${code}`, {credentials: "omit"});
  if (res.status === 404 || !/\/books\/\d+/.test(res.url)) return {missing: true};
  const doc = parse(await res.text());
  const num = (sel) => { const e = doc.querySelector(sel); return e ? +e.textContent.trim() : null; };
  return {id: res.url.match(/\/books\/(\d+)/)[1], reg: num(".bm-details-side__pickup"), rev: num(".supplement__review .supplement__value"), pct: num(".supplement__value.average")};
}

async function gh(method, path, token, body) {
  const r = await fetch(`https://api.github.com/repos/${REPO}/contents/${path}`, {method, cache: "no-store",
    headers: {Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json"}, body: body && JSON.stringify(body)});
  if (r.status === 409 || r.status === 422) { const e = new Error("conflict"); e.conflict = true; throw e; }
  if (!r.ok && r.status !== 404) throw new Error(`GitHub ${r.status}: ${(await r.text()).slice(0, 200)}`);
  return r.status === 404 ? null : r.json();
}
// 毎回最新の版を読み直してから書く。ぶつかったら待って3回までやり直す
async function save(token, path, db, message) {
  for (let k = 0; k < 4; k++) {
    try {
      const cur = await gh("GET", path + "?ref=main&t=" + Date.now(), token);
      const merged = cur ? {...JSON.parse(unb64(cur.content)), ...db} : db;
      await gh("PUT", path, token, {message, content: b64(JSON.stringify(merged, null, 0)), sha: cur && cur.sha, branch: "main"});
      return;
    } catch (e) {
      if (!e.conflict || k === 3) throw e;
      log(`— 保存がぶつかったので ${5 * (k + 1)}秒待ってやり直します —`); await sleep(5000 * (k + 1));
    }
  }
}
// GitHub のファイルを読む。配信の一時保存で古い中身が返らないよう、API から直接読む（鍵があれば使う）
let TOKEN = null;
const raw = async (p) => {
  try {
    const r = await fetch(`https://api.github.com/repos/${REPO}/contents/${p}?ref=main&t=${Date.now()}`, {cache: "no-store",
      headers: {Accept: "application/vnd.github.raw+json", ...(TOKEN ? {Authorization: `Bearer ${TOKEN}`} : {})}});
    if (r.ok) return await r.json();
  } catch (e) {}
  try { return await (await fetch(`https://raw.githubusercontent.com/${REPO}/main/${p}?t=${Date.now()}`, {cache: "no-store"})).json(); } catch (e) { return {}; }
};

(async () => {
  const {token} = await chrome.storage.local.get("token");
  TOKEN = token || null;
  const saving = mode !== "test";
  if (saving && !token) { st("GitHubの鍵が未設定です。拡張機能のボタンから保存してください。"); return; }
  await chrome.storage.local.set({running: Date.now()});
  const tj = await raw("docs/targets.json");
  log(`対象の一覧：${Array.isArray(tj) ? tj.length : 0} 冊（GitHubから読み込み）`);
  const targets = Array.isArray(tj) ? tj.filter(i => /^978\d{10}$/.test(i)) : [];
  const pa = await raw("data/amazon.json"), pb = await raw("data/bookmeter.json");
  const ym = new Date().toISOString().slice(0, 7), today = new Date().toISOString().slice(0, 10);
  let todo;
  if (mode === "retry") todo = targets.filter(i => pa[i]?.missing || pb[i]?.missing || !pa[i] || !pb[i] || (pa[i]?.via === "search" && !pa[i]?.paper) || pa[i]?.redo);
  else todo = targets.filter(i => (pa[i]?.fetched || "").slice(0, 7) !== ym || (pb[i]?.fetched || "").slice(0, 7) !== ym);
  if (mode === "test") todo = todo.slice(0, 5);
  const A = {}, B = {}; let n = 0, amzOk = 0, bmOk = 0, stop = false;
  // サイトごとの順番待ち：同じサイトへの読み込みは 2.5〜5 秒空ける。Amazon と読書メーターは同時に進める
  const limiter = () => { let last = 0, chain = Promise.resolve();
    return (fn) => { const p = chain.then(async () => { const w = last + 2500 + Math.random() * 2500 - Date.now(); if (w > 0) await sleep(w);
      try { return await fn(); } finally { last = Date.now(); } }); chain = p.catch(() => {}); return p; }; };
  const amz = limiter(), bmq = limiter();
  async function one(i) {
    if (stop) return;
    const lines = [];
    try {
      const knownId = pb[i]?.via === "search" && pb[i]?.id;  // 書名検索で見つけたページは、そのページを直接読む（番号経由の結果で上書きしない）
      const bmFirst = bmq(() => knownId ? bookmeter(knownId, true) : bookmeter(isbn10(i)));   // 読書メーターは Amazon と同時に始める
      // ── Amazon ──
      const known = pa[i]?.paper ? pa[i].asin : null;  // 紙の本と確かめた番号だけ使う
      let asin = known || isbn10(i), how = known ? "保存済みの番号" : "ISBN-10";
      let r = await amz(() => amazonPage(asin));
      if (r.missing) { const f = await amz(() => amazonSearch(i)); if (f.captcha) r = f; else if (f.asin) { asin = f.asin; how = "ISBN-13で検索"; r = await amz(() => amazonPage(asin)); } }
      // Kindle版などのページだったら、紙の本のページに乗り換えて読み直す
      if (!r.missing && !r.captcha && !r.paper && r.paperAsin) { asin = r.paperAsin; how += "→紙の本に乗り換え"; r = await amz(() => amazonPage(asin)); }
      if (r.captcha) { stop = true; log(`${i} Amazonで画像認証が出たので止めます。Amazonを普通に開いて認証を済ませてから、もう一度実行してください。`); }
      else {
        A[i] = r.missing ? {missing: true, fetched: today} : {rating: r.rating, count: r.count, asin, fetched: today, ...(r.paper && asin !== isbn10(i) ? {paper: true} : {}), ...(r.paper ? {} : {notPaper: true})};
        if (!r.missing) amzOk++;
        lines.push(`Amazon[${how}] ${r.missing ? "見つからない" : `${asin}${r.paper ? "（紙）" : "（紙の本と確かめられず）"} ★${r.rating} ${r.count}件 ${r.title || ""}`}`);
      }
      // ── 読書メーター ──
      let b = await bmFirst, bhow = knownId ? "保存済みのページ" : "ISBN-10";
      if (b.missing && A[i] && !A[i].missing && asin !== isbn10(i)) { b = await bmq(() => bookmeter(asin)); bhow = "商品番号"; }
      B[i] = b.missing ? {missing: true, fetched: today} : {...b, asin: knownId ? (pb[i].asin || A[i]?.asin) : A[i]?.asin, fetched: today, ...(knownId ? {via: "search"} : {})};
      if (!b.missing) bmOk++;
      lines.push(`読書メーター[${bhow}] ${b.missing ? "見つからない" : `登録${b.reg} 感想${b.rev} 評価${b.pct}%`}`);
    } catch (e) { lines.push("エラー " + String(e).slice(0, 80)); }
    n++; st(`${n} / ${todo.length} 冊目（Amazon ${amzOk}・読書メーター ${bmOk}）`);
    log(`${i}  ` + lines.join("　／　"));
  }
  // 40冊ずつ区切って、3冊を同時に進める（各サイトの順番待ちで間隔は保たれる）。区切りごとに保存
  for (let k = 0; k < todo.length && !stop; k += 40) {
    const chunk = todo.slice(k, k + 40); let q = 0;
    await Promise.all([0, 1, 2].map(async () => { while (q < chunk.length && !stop) await one(chunk[q++]); }));
    if (saving && k + 40 < todo.length) { await save(token, "data/amazon.json", A, "Amazonの評価を更新（拡張機能）"); await save(token, "data/bookmeter.json", B, "読書メーターの評価を更新（拡張機能）"); log("— 途中まで保存しました —"); }
  }
  if (saving && Object.keys(A).length) await save(token, "data/amazon.json", A, "Amazonの評価を更新（拡張機能）");
  if (saving && Object.keys(B).length) await save(token, "data/bookmeter.json", B, "読書メーターの評価を更新（拡張機能）");
  // 読書メーターで見つからなかった本は、GitHub 側の書名検索を起動する
  const bmMiss = Object.values(B).filter(v => v.missing).length;
  if (saving && bmMiss) {
    const cur = await gh("GET", "trigger/search.txt?ref=main&t=" + Date.now(), token);
    await gh("PUT", "trigger/search.txt", token, {message: "読書メーター：書名で探し直す（拡張機能から起動）", content: b64(`LIMIT=0 ${Date.now()}\n`), sha: cur && cur.sha, branch: "main"});
    log(`— 読書メーターで見つからなかった ${bmMiss} 冊の書名検索を GitHub で始めました —`);
  }
  const result = `Amazon ${amzOk}・読書メーター ${bmOk}（対象 ${todo.length}）`;
  st((saving ? "終了：" : "試し読み終了（保存していません）：") + result);
  if (mode === "full" || mode === "auto") await chrome.storage.local.set({lastMonth: ym, lastResult: result});
  await chrome.storage.local.set({running: 0});
  if (mode === "auto") setTimeout(() => window.close(), 5000);
})().catch(e => { st("エラー：" + e.message); chrome.storage.local.set({running: 0}); });
