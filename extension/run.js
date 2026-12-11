const REPO = "nzanke/lightnovel", PATH = "data/amazon.json";
const mode = new URLSearchParams(location.search).get("mode") || "test";
const st = (s) => document.getElementById("st").textContent = s;
const log = (s) => { const el = document.getElementById("log"); el.textContent = s + "\n" + el.textContent.slice(0, 20000); };
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
function isbn10(i) { const b = i.slice(3, 12); let s = 0; for (let k = 0; k < 9; k++) s += (10 - k) * +b[k]; const c = (11 - s % 11) % 11; return b + (c === 10 ? "X" : c); }
function b64(s) { return btoa(String.fromCharCode(...new TextEncoder().encode(s))); }
function unb64(s) { return new TextDecoder().decode(Uint8Array.from(atob(s.replace(/\n/g, "")), c => c.charCodeAt(0))); }

async function readAmazon(isbn, asin) {
  const res = await fetch(`https://www.amazon.co.jp/dp/${asin || isbn10(isbn)}`, {credentials: "include"});
  const h = await res.text();
  if (/captcha|validateCaptcha/i.test(h) && !/productTitle/.test(h)) return {captcha: true, status: res.status};
  if (res.status === 404 || !/productTitle/.test(h)) return {missing: true, status: res.status};
  const title = (h.match(/id="productTitle"[^>]*>\s*([^<]+)/) || [])[1];
  const avg = h.match(/acrPopover[\s\S]{0,600}?5つ星のうち\s*([\d.]+)/) || h.match(/5つ星のうち\s*([\d.]+)/);
  const cnt = h.match(/id="acrCustomerReviewText"[^>]*>\s*[(（]?([\d,]+)/);
  return {rating: avg ? +avg[1] : null, count: cnt ? +cnt[1].replace(/,/g, "") : 0, title: title && title.trim().slice(0, 60)};
}

// ISBNのページが見つからない本を、ISBN-13 → 書名＋著者の順に検索して商品（ASIN）を探す
const norm = (x) => (x || "").normalize("NFKC").replace(/[\s　・、。,.!?！？～〜―\-‐「」『』【】（）()\[\]]/g, "").toLowerCase();
async function searchAmazon(b) {
  const title = (b.t || "").replace(/^【[^】]*】/, ""), author = (b.a || "").split(/[\s　]/)[0];
  for (const q of [b.isbn, `${title} ${author}`]) {
    const res = await fetch(`https://www.amazon.co.jp/s?k=${encodeURIComponent(q)}&i=stripbooks`, {credentials: "include"});
    const h = await res.text();
    if (/captcha|validateCaptcha/i.test(h) && !/s-result-item/.test(h)) return {captcha: true};
    const doc = new DOMParser().parseFromString(h, "text/html");
    for (const it of doc.querySelectorAll('[data-component-type="s-search-result"][data-asin]')) {
      const asin = it.getAttribute("data-asin"), txt = it.textContent || "";
      if (!asin) continue;
      // 形式の欄に紙の本の表記があるものだけ（Kindle版・オーディオブックは除く）
      const formats = [...it.querySelectorAll("a, span")].map(e => (e.textContent || "").trim()).filter(x => /^(文庫|単行本|新書|ペーパーバック|単行本（ソフトカバー）|Kindle版|Kindle版 \(電子書籍\)|Audible版)$/.test(x));
      const paper = formats.some(x => !/Kindle|Audible/.test(x));
      if (!paper) continue;
      if (norm(txt).includes(norm(title).slice(0, 12))) {
        // 紙の形式のリンクに別の商品番号が付いていれば、そちらを使う
        const link = [...it.querySelectorAll("a")].find(a => /^(文庫|単行本|新書|ペーパーバック)/.test((a.textContent || "").trim()) && /\/dp\/[A-Z0-9]{10}/.test(a.getAttribute("href") || ""));
        const m = link && link.getAttribute("href").match(/\/dp\/([A-Z0-9]{10})/);
        return {asin: m ? m[1] : asin};
      }
    }
    await sleep(2500);
  }
  return {};
}

async function gh(method, url, token, body) {
  const r = await fetch(`https://api.github.com/repos/${REPO}/contents/${url}`, {method, cache: "no-store",
    headers: {Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json"}, body: body && JSON.stringify(body)});
  if (r.status === 409 || r.status === 422) { const e = new Error("conflict"); e.conflict = true; throw e; }
  if (!r.ok && r.status !== 404) throw new Error(`GitHub ${r.status}: ${(await r.text()).slice(0, 200)}`);
  return r.status === 404 ? null : r.json();
}
// 保存：毎回最新の版を読み直してから書く。ぶつかったら待って3回までやり直す
async function save(token, db) {
  for (let k = 0; k < 4; k++) {
    try {
      const cur = await gh("GET", PATH + "?ref=main&t=" + Date.now(), token);
      const merged = cur ? {...JSON.parse(unb64(cur.content)), ...db} : db;
      await gh("PUT", PATH, token, {message: "Amazonの評価を更新（拡張機能）", content: b64(JSON.stringify(merged, null, 0)), sha: cur && cur.sha, branch: "main"});
      return;
    } catch (e) {
      if (!e.conflict || k === 3) throw e;
      log(`— 保存がぶつかったので ${5 * (k + 1)}秒待ってやり直します —`);
      await sleep(5000 * (k + 1));
    }
  }
}

(async () => {
  const {token} = await chrome.storage.local.get("token");
  if (mode !== "test" && mode !== "fixtest" && !token) { st("GitHubの鍵が未設定です。拡張機能のボタンから保存してください。"); return; }
  await chrome.storage.local.set({running: Date.now()});
  const targets = await (await fetch(`https://raw.githubusercontent.com/${REPO}/main/docs/targets.json?t=${Date.now()}`)).json();
  const ym = new Date().toISOString().slice(0, 7), today = new Date().toISOString().slice(0, 10);
  let prev = {};
  try { prev = await (await fetch(`https://raw.githubusercontent.com/${REPO}/main/${PATH}?t=${Date.now()}`)).json(); } catch (e) {}
  let todo = targets.filter(i => /^978\d{10}$/.test(i) && (prev[i]?.fetched || "").slice(0, 7) !== ym);
  if (mode === "test") todo = targets.filter(i => /^978\d{10}$/.test(i)).slice(0, 5);
  // 読書メーターで見つけた紙の本の商品番号
  const bamOf = {};
  try { for (const b of (await (await fetch(`https://raw.githubusercontent.com/${REPO}/main/docs/data.json?t=${Date.now()}`)).json()).books) if (b.bam) bamOf[b.isbn] = b.bam; } catch (e) {}
  // 探し直し：ISBNで見つからなかった本だけ（fixtest は5冊・保存しない）
  const fixing = mode === "fix" || mode === "fixtest";
  let info = {};
  if (fixing) {
    const d = await (await fetch(`https://raw.githubusercontent.com/${REPO}/main/docs/data.json?t=${Date.now()}`)).json();
    for (const b of d.books) info[b.isbn] = b;
    todo = Object.keys(prev).filter(i => info[i] && ((prev[i].missing && (!prev[i].searched || info[i].bam)) || (prev[i].via === "search" && !prev[i].paper)));  // 紙の本と確かめずに保存した本も取り直す
    if (mode === "fixtest") todo = todo.slice(0, 5);
  }
  const db = {}; let ok = 0, miss = 0;
  for (let n = 0; n < todo.length; n++) {
    const i = todo[n];
    st(`${n + 1} / ${todo.length} 件目を読んでいます（取得 ${ok}・商品なし ${miss}）`);
    let r;
    try {
      if (fixing) {
        // 読書メーターのページに載っていた商品番号があれば、それを使う
        const f = info[i].bam ? {asin: info[i].bam} : await searchAmazon(info[i]);
        if (f.captcha) r = {captcha: true};
        else if (!f.asin) r = {missing: true, searched: true};
        else { await sleep(2000); r = {...(await readAmazon(i, f.asin)), asin: f.asin, via: "search"}; }
      } else {
        const known = bamOf[i] || (prev[i]?.via === "search" ? prev[i].asin : null);  // 紙の本の番号がわかっていれば、そのページを直接読む
        r = {...(await readAmazon(i, known)), ...(known ? {asin: known, via: "search"} : {})};
      }
    } catch (e) { r = {error: String(e).slice(0, 80)}; }
    if (r.captcha) {
      log(`${i} 画像認証が出たので止めます。Amazonを普通に開いて認証を済ませてから、もう一度実行してください。`);
      break;
    }
    log(`${i} ${JSON.stringify(r)}`);
    if (r.error) { await sleep(5000); continue; }
    if (r.missing) miss++; else ok++;
    db[i] = {rating: r.rating ?? null, count: r.count ?? 0, missing: !!r.missing, fetched: today,
             ...(r.asin ? {asin: r.asin, via: "search", paper: true} : {}), ...(r.searched ? {searched: today} : {})};
    if (mode !== "test" && mode !== "fixtest" && Object.keys(db).length % 50 === 0) { await save(token, db); log("— 途中まで保存しました —"); }
    await sleep(3000 + Math.random() * 3000);
  }
  if (mode !== "test" && mode !== "fixtest" && Object.keys(db).length) await save(token, db);
  const result = `取得 ${ok}・商品なし ${miss}（対象 ${todo.length}）`;
  st((mode === "test" || mode === "fixtest" ? "試し読み終了（保存していません）：" : "終了：") + result);
  if (mode === "full" || mode === "auto") await chrome.storage.local.set({lastMonth: ym, lastResult: result});
  await chrome.storage.local.set({running: 0});
  if (mode === "auto") setTimeout(() => window.close(), 5000);
})().catch(e => { st("エラー：" + e.message); chrome.storage.local.set({running: 0}); });
