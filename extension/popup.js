const $ = (id) => document.getElementById(id);
chrome.storage.local.get(["token", "lastMonth", "lastResult"]).then(({token, lastMonth, lastResult}) => {
  if (token) $("tok").placeholder = "保存済み（変えるときだけ入力）";
  $("st").textContent = lastMonth ? `前回：${lastMonth}　${lastResult || ""}` : "まだ取得していません";
});
$("save").onclick = async () => { const t = $("tok").value.trim(); if (t) { await chrome.storage.local.set({token: t}); $("st").textContent = "鍵を保存しました"; $("tok").value = ""; } };
$("test").onclick = () => chrome.tabs.create({url: chrome.runtime.getURL("run.html?mode=test")});
$("run").onclick = () => chrome.tabs.create({url: chrome.runtime.getURL("run.html?mode=full")});
$("fixtest").onclick = () => chrome.tabs.create({url: chrome.runtime.getURL("run.html?mode=fixtest")});
$("fix").onclick = () => chrome.tabs.create({url: chrome.runtime.getURL("run.html?mode=fix")});
