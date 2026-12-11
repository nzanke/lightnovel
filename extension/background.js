// 毎日1回、今月まだ取得していなければ取得ページを裏のタブで開く
chrome.runtime.onInstalled.addListener(() => chrome.alarms.create("monthly", {periodInMinutes: 360}));
chrome.runtime.onStartup.addListener(() => chrome.alarms.create("monthly", {periodInMinutes: 360}));
chrome.alarms.onAlarm.addListener(async (a) => {
  if (a.name !== "monthly") return;
  const {token, lastMonth, running} = await chrome.storage.local.get(["token", "lastMonth", "running"]);
  const ym = new Date().toISOString().slice(0, 7);
  if (!token || lastMonth === ym || (running && Date.now() - running < 3 * 3600e3)) return;
  chrome.tabs.create({url: chrome.runtime.getURL("run.html?mode=auto"), active: false});
});
