import { SITES } from './lib.js';

const $ = (id) => document.getElementById(id);
const when = (t) => new Date(t).toLocaleString('tr-TR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

async function render() {
  const { run, status = {} } = await chrome.storage.local.get(['run', 'status']);
  $('sites').replaceChildren(...SITES.map((s) => {
    const li = document.createElement('li');
    const name = document.createElement('b');
    const info = document.createElement('span');
    const st = status[s.id];
    name.textContent = s.name;
    if (!st) info.textContent = 'Henüz okunmadı';
    else if (st.error) info.textContent = `${when(st.at)}: ${st.error === 'dogrulama' ? 'site doğrulama istedi' : st.error}`;
    else info.textContent = `${when(st.at)}: ${st.listed} kampanya, ${st.read} sayfa okundu${st.failed ? `, ${st.failed} açılamadı` : ''}`;
    li.className = st?.error ? 'bad' : '';
    const text = document.createElement('div');
    text.append(name, info);
    const one = document.createElement('button');
    one.type = 'button';
    one.textContent = 'Tara';
    one.setAttribute('aria-label', `${s.name}: yalnızca bunu tara`);
    one.disabled = !!run; // aynı anda tek tarama
    one.onclick = () => chrome.runtime.sendMessage({ type: 'start', sites: [s.id] });
    li.append(text, one);
    return li;
  }));
  const site = run && SITES.find((s) => s.id === run.sites[0]);
  $('now').textContent = !run ? 'Chrome açıkken kendiliğinden çalışır.'
    : run.stage === 'list' ? `${site.name}: liste okunuyor` : `${site.name}: ${run.queue.length} sayfa kaldı`;
  $('go').textContent = run ? 'Durdur' : 'Hepsini tara';
  $('go').onclick = () => chrome.runtime.sendMessage({ type: run ? 'stop' : 'start' });
}
chrome.storage.onChanged.addListener(render);
render();
