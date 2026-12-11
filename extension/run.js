const REPO = "nzanke/lightnovel", PATH = "data/amazon.json";
const mode = new URLSearchParams(location.search).get("mode") || "test";
const st = (s) => document.getElementById("st").textContent = s;
const log = (s) => { const el = document.getElementById("log"); el.textContent = s + "\n" + el.textContent.slice(0, 20000); };
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
function isbn10(i) { const b = i.slice(3, 12); let s = 0; for (let k = 0; k < 9; k++) s += (10 - k) * +b[k]; const c = (11 - s % 11) % 11; return b + (c === 10 ? "X" : c); }
function b64(s) { return btoa(String.fromCharCode(...new TextEncoder().encode(s))); }
function unb64(s) { return new TextDecoder().decode(Uint8Array.from(atob(s.replace(/\n/g, "")), c => c.charCodeAt(0))); }

async function readAmazon(isbn) {
  const res = await fetch(`https://www.amazon.co.jp/dp/${isbn10(isbn)}`, {credentials: "include"});
  const h = await res.text();
  if (/captcha|validateCaptcha/i.test(h) && !/productTitle/.test(h)) return {captcha: true, status: res.status};
  if (res.status === 404 || !/productTitle/.test(h)) return {missing: true, status: res.status};
  const title = (h.match(/id="productTitle"[^>]*>\s*([^<]+)/) || [])[1];
  const avg = h.match(/acrPopover[\s\S]{0,600}?5つ星のうち\s*([\d.]+)/) || h.match(/5つ星のうち\s*([\d.]+)/);
  const cnt = h.match(/id="acrCustomerReviewText"[^>]*>\s*[(（]?([\d,]+)/);
  return {rating: avg ? +avg[1] : null, count: cnt ? +cnt[1].replace(/,/g, "") : 0, title: title && title.trim().slice(0, 60)};
}

async function gh(method, url, token, body) {
  const r = await fetch(`https://api.github.com/repos/${REPO}/contents/${url}`, {method, headers: {Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json"}, body: body && JSON.stringify(body)});
  if (!r.ok && r.status !== 404) throw new Error(`GitHub ${r.status}: ${(await r.text()).slice(0, 200)}`);
  return r.status === 404 ? null : r.json();
}
async function save(token, db) {
  const cur = await gh("GET", PATH + "?ref=main", token);
  let merged = db;
  if (cur) { merged = {...JSON.parse(unb64(cur.content)), ...db}; }
  await gh("PUT", PATH, token, {message: "Amazonの評価を更新（拡張機能）", content: b64(JSON.stringify(merged, null, 0)), sha: cur && cur.sha, branch: "main"});
}

(async () => {
  const {token} = await chrome.storage.local.get("token");
  if (mode !== "test" && !token) { st("GitHubの鍵が未設定です。拡張機能のボタンから保存してください。"); return; }
  await chrome.storage.local.set({running: Date.now()});
  const targets = await (await fetch(`https://raw.githubusercontent.com/${REPO}/main/docs/targets.json?t=${Date.now()}`)).json();
  const ym = new Date().toISOString().slice(0, 7), today = new Date().toISOString().slice(0, 10);
  let prev = {};
  try { prev = await (await fetch(`https://raw.githubusercontent.com/${REPO}/main/${PATH}?t=${Date.now()}`)).json(); } catch (e) {}
  let todo = targets.filter(i => /^978\d{10}$/.test(i) && (prev[i]?.fetched || "").slice(0, 7) !== ym);
  if (mode === "test") todo = targets.filter(i => /^978\d{10}$/.test(i)).slice(0, 5);
  const db = {}; let ok = 0, miss = 0;
  for (let n = 0; n < todo.length; n++) {
    const i = todo[n];
    st(`${n + 1} / ${todo.length} 件目を読んでいます（取得 ${ok}・商品なし ${miss}）`);
    let r;
    try { r = await readAmazon(i); } catch (e) { r = {error: String(e).slice(0, 80)}; }
    if (r.captcha) {
      log(`${i} 画像認証が出たので止めます。Amazonを普通に開いて認証を済ませてから、もう一度実行してください。`);
      break;
    }
    log(`${i} ${JSON.stringify(r)}`);
    if (r.error) { await sleep(5000); continue; }
    if (r.missing) miss++; else ok++;
    db[i] = {rating: r.rating ?? null, count: r.count ?? 0, missing: !!r.missing, fetched: today};
    if (mode !== "test" && Object.keys(db).length % 50 === 0) { await save(token, db); log("— 途中まで保存しました —"); }
    await sleep(3000 + Math.random() * 3000);
  }
  if (mode !== "test" && Object.keys(db).length) await save(token, db);
  const result = `取得 ${ok}・商品なし ${miss}（対象 ${todo.length}）`;
  st((mode === "test" ? "試し読み終了（保存していません）：" : "終了：") + result);
  if (mode !== "test") await chrome.storage.local.set({lastMonth: ym, lastResult: result});
  await chrome.storage.local.set({running: 0});
  if (mode === "auto") setTimeout(() => window.close(), 5000);
})().catch(e => { st("エラー：" + e.message); chrome.storage.local.set({running: 0}); });
