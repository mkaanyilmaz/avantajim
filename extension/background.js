import { SITES, campaignLinks, chunkPages, isChallenge, isDue, linksToRead, toDataUrl } from './lib.js';
import * as readers from './readers.js';

const PAGE_DELAY = 3000;
const MAX_CLICKS = 60;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const store = chrome.storage.local;
const get = async (key, fallback) => (await store.get(key))[key] ?? fallback;

// Durum depoda tutulur: Chrome arka plan betiğini kapatırsa tarama kaldığı sayfadan sürer.
// run = { sites: [id], stage: 'list'|'pages', links, queue, count, failed, failStreak, listOk, tabId, startedAt }
let running = false;

// --- Sayfanın içinde çalışan işlevler
function readPage() {
  const root = document.querySelector('main') ?? document.body;
  const text = root.innerText.replace(/\n{3,}/g, '\n\n').trim();
  return {
    title: document.title, heading: document.querySelector('h1')?.innerText.trim() ?? '',
    text: text.slice(0, 20_000), textLength: text.length,
    status: performance.getEntriesByType('navigation')[0]?.responseStatus ?? 0,
    links: [...document.querySelectorAll('a[href]')].map((a) => a.href),
  };
}
function clickMore() {
  const more = [...document.querySelectorAll('button, a')].find((b) => /^daha fazla/i.test(b.innerText.trim()) && b.offsetParent);
  more?.click();
  return !!more;
}

async function inPage(tabId, func) {
  const [r] = await chrome.scripting.executeScript({ target: { tabId }, func });
  return r.result;
}

async function ensureTab(run) {
  if (run.tabId) {
    try { await chrome.tabs.get(run.tabId); return run.tabId; } catch { /* sekme kapatılmış */ }
  }
  run.tabId = (await chrome.tabs.create({ url: 'about:blank', active: false })).id;
  await store.set({ run });
  return run.tabId;
}

async function openPage(run, url) {
  const tabId = await ensureTab(run);
  await chrome.tabs.update(tabId, { url });
  await sleep(500);
  for (let i = 0; i < 60 && (await chrome.tabs.get(tabId)).status !== 'complete'; i++) await sleep(500);
  await sleep(1500);
  let page = await inPage(tabId, readPage);
  // Normal tarayıcı kontrolden kendiliğinden geçebilir; 20 saniye beklenir, geçmezse bırakılır.
  for (let i = 0; i < 10 && isChallenge(page); i++) {
    await sleep(2000);
    page = await inPage(tabId, readPage).catch(() => page);
  }
  if (isChallenge(page)) throw new Error('dogrulama');
  if (page.status >= 400) throw new Error(`HTTP ${page.status}`);
  return page;
}

async function readLists(run, site) {
  const found = new Set();
  for (const url of site.lists) {
    let page = await openPage(run, url);
    campaignLinks(site, page.links).forEach((l) => found.add(l));
    for (let i = 0; i < MAX_CLICKS; i++) {
      const before = found.size;
      if (!(await inPage(run.tabId, clickMore))) break;
      for (let j = 0; j < 4 && found.size === before; j++) {
        await sleep(1500);
        page = await inPage(run.tabId, readPage);
        campaignLinks(site, page.links).forEach((l) => found.add(l));
      }
      if (found.size === before) break;
    }
    await sleep(PAGE_DELAY);
  }
  if (!found.size) throw new Error('Kampanya bulunamadı');
  return [...found];
}

/** Avantajların hepsi tek sayfadaysa: her birini ayrı kampanya sayfası gibi saklar. */
async function readSingle(run, site) {
  await openPage(run, site.lists[0]);
  await sleep(3000); // içerik sonradan yüklenir
  let result = await inPage(run.tabId, readers[site.reader]);
  for (let i = 0; result?.wait && i < 500; i++) {
    await sleep(result.wait);
    result = await inPage(run.tabId, readers[site.reader]);
  }
  const offers = (result?.done ?? []).filter((o) => o.text);
  if (!offers.length) throw new Error('Avantaj bulunamadı; sayfa yapısı değişmiş olabilir');
  for (const o of offers) {
    await store.set({ [`page:${run.count++}`]: { url: site.link(o.key), read_at: new Date().toISOString(), title: o.heading, heading: o.heading, text: o.text, textLength: o.text.length, status: 200 } });
  }
  return offers.map((o) => site.link(o.key));
}

async function finishSite(run, site, error) {
  const all = await store.get(null);
  const keys = Object.keys(all).filter((k) => k.startsWith('page:'));
  const pages = keys.map((k) => all[k]);
  const now = Date.now();
  const stamp = new Date(now).toISOString().replace(/[-:]/g, '').slice(0, 15);
  const chunks = chunkPages(pages);
  for (const [i, chunk] of chunks.entries()) {
    await chrome.downloads.download({
      url: toDataUrl({
        version: 1, source: site.id, scanned_at: new Date(now).toISOString(), part: i + 1, parts: chunks.length,
        list_ok: run.listOk, error, links: run.links, failed: run.failed, pages: chunk,
      }),
      filename: `avantajim/${site.id}-${stamp}-${i + 1}.json`, saveAs: false, conflictAction: 'uniquify',
    });
  }
  const status = await get('status', {});
  status[site.id] = { at: now, error, listed: run.links.length, read: pages.length, failed: run.failed.length };
  await store.set({ status });
  await store.remove(keys);
  if (error) {
    chrome.notifications.create({
      type: 'basic', iconUrl: 'icon.png', title: `${site.name} okunamadı`,
      message: error === 'dogrulama' ? 'Site doğrulama istedi, tarama durduruldu. Sayfayı kendin açıp yeniden deneyebilirsin.' : error,
    });
  }
}

const fresh = (sites, tabId = null) => ({ sites, stage: 'list', links: [], queue: [], count: 0, failed: [], failStreak: 0, listOk: false, tabId, startedAt: Date.now() });

async function step(run) {
  const site = SITES.find((s) => s.id === run.sites[0]);
  let error = null;
  if (run.stage === 'list') {
    const lastTry = await get('lastTry', {});
    await store.set({ lastTry: { ...lastTry, [site.id]: Date.now() } });
    try {
      run.links = site.reader ? await readSingle(run, site) : await readLists(run, site);
      run.listOk = true;
      run.queue = site.reader ? [] : linksToRead(run.links, await get('readAt', {}), Date.now());
      run.stage = 'pages';
    } catch (e) { error = e.message; }
  } else if (run.queue.length) {
    const url = run.queue.shift();
    try {
      const page = await openPage(run, url);
      if (page.textLength < 200) throw new Error('metin çok kısa');
      const { links, ...content } = page;
      await store.set({ [`page:${run.count++}`]: { url, read_at: new Date().toISOString(), ...content }, readAt: { ...(await get('readAt', {})), [url]: Date.now() } });
      run.failStreak = 0;
    } catch (e) {
      if (e.message === 'dogrulama') error = e.message;
      run.failed.push({ url, error: e.message });
      if (++run.failStreak >= 5) error ??= 'Art arda 5 sayfa açılamadı, tarama durduruldu.';
    }
    await sleep(PAGE_DELAY);
  }
  if ((await get('run', null))?.startedAt !== run.startedAt) return null; // durduruldu
  if (error || (run.stage === 'pages' && !run.queue.length)) {
    await finishSite(run, site, error);
    const next = run.sites.slice(1);
    if (!next.length) {
      if (run.tabId) await chrome.tabs.remove(run.tabId).catch(() => {});
      await store.remove('run');
      await chrome.alarms.clear('tick');
      return null;
    }
    run = { ...fresh(next, run.tabId), startedAt: run.startedAt };
  }
  await store.set({ run });
  return run;
}

async function work() {
  if (running) return;
  running = true;
  try {
    let run = await get('run', null);
    while (run) run = await step(run);
  } finally {
    running = false;
  }
}

async function start(sites) {
  if (!sites.length || (await get('run', null))) return;
  await store.remove(Object.keys(await store.get(null)).filter((k) => k.startsWith('page:')));
  await store.set({ run: fresh(sites) });
  await chrome.alarms.create('tick', { periodInMinutes: 1 });
  work();
}

async function stop() {
  const run = await get('run', null);
  await store.remove('run');
  await chrome.alarms.clear('tick');
  if (run?.tabId) await chrome.tabs.remove(run.tabId).catch(() => {});
}

async function startDue() {
  const lastTry = await get('lastTry', {});
  await start(SITES.filter((s) => isDue(s, lastTry[s.id], Date.now())).map((s) => s.id));
}

chrome.runtime.onInstalled.addListener(async () => {
  await stop(); // eski sürümden yarım kalan tarama düğmeleri kilitlemesin
  await chrome.alarms.create('check', { delayInMinutes: 5, periodInMinutes: 60 });
});
chrome.alarms.onAlarm.addListener((a) => (a.name === 'tick' ? work() : startDue()));
chrome.runtime.onMessage.addListener((m, _s, reply) => {
  if (m.type === 'start') start(m.sites ?? SITES.map((s) => s.id)).then(() => reply(true));
  else if (m.type === 'stop') stop().then(() => reply(true));
  else return false;
  return true;
});
