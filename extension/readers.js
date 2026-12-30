// Bütün kampanyaları tek sayfada duran siteler. Bu işlevler sayfanın içinde çalışır: dışarıdan bir şey kullanamazlar.
// Sonuç { done: [{ key, heading, text }] }; sayfanın beklemesi gerekiyorsa { wait: ms }.

/** Hepsiburada Premium: kampanyalar sayfayla gelen veride hazır durur. */
export function readHepsiburada() {
  const { campaigns, premiumAdvantages } = JSON.parse(document.getElementById('__NEXT_DATA__').textContent).props.pageProps;
  const plain = (html) => new DOMParser().parseFromString(html.replace(/<\/(p|li|div|h\d)>|<br\s*\/?>/g, '\n'), 'text/html')
    .body.textContent.split('\n').map((l) => l.replace(/\s+/g, ' ').trim()).filter(Boolean).join('\n');
  const found = new Map();
  for (const c of [...(campaigns ?? []).flatMap((t) => t.campaigns ?? []), ...(premiumAdvantages?.campaigns ?? [])]) {
    const d = c.campaignDetails ?? c;
    const heading = (d.name || d.title || c.title || '').replace(/\s+/g, ' ').trim();
    const html = d.description?.length > (c.description?.length ?? 0) ? d.description : c.description ?? '';
    if (heading && !c.isExpired && !found.has(heading)) found.set(heading, { key: d.id ?? c.id, heading, text: plain(html) });
  }
  return { done: [...found.values()] };
}

/** Trendyol Plus: koşullar soru-cevap sekmelerinde ve kupon pencerelerinde yazar; hepsi sırayla açılıp okunur.
 * Chrome arka plan sekmesindeki beklemeleri dakikada bire düşürdüğü için burada beklenmez: her çağrı bir adım atar ve
 * { wait: ms } döner, eklenti bekleyip yeniden çağırır. Bitince { done: kayıtlar } döner.
 */
export function readTrendyol() {
  globalThis.trendyolSteps ??= steps();
  const { value, done } = globalThis.trendyolSteps.next();
  return done ? { done: value } : { wait: value };

  function* steps() {
    const label = (e) => e.textContent.replace(/\s+/g, ' ').trim();
    const visible = (sel) => [...document.querySelectorAll(sel)].filter((e) => e.offsetParent);
    const lines = () => document.body.innerText.split('\n').map((l) => l.trim()).filter(Boolean);
    const slug = (s) => s.toLocaleLowerCase('tr').replace(/ı/g, 'i').normalize('NFKD').replace(/[^a-z0-9]+/g, (m) => (/[\u0300-\u036f]/.test(m) ? '' : '-')).replace(/^-|-$/g, '');
    const questions = (root) => [...root.querySelectorAll('button, [role=button], summary')].filter((b) => label(b).endsWith('?'));
    const cards = lines();
    const title = visible('*').find((e) => !e.children.length && label(e) === 'Sıkça Sorulan Sorular');
    let faq = title;
    while (faq && questions(faq).length < 2) faq = faq.parentElement;
    const tabs = faq ? [...faq.querySelectorAll('button')].filter((b) => label(b) && !label(b).endsWith('?') && label(b).length < 30).map(label) : [];
    const out = [];
    for (const name of tabs) {
      [...faq.querySelectorAll('button')].find((b) => label(b) === name)?.click();
      yield 500;
      for (const q of questions(faq)) {
        if (q.getAttribute('aria-expanded') !== 'true') { q.click(); yield 120; }
      }
      yield 300;
      const text = faq.innerText;
      const last = `${tabs.at(-1)}\n`;
      const offer = cards.find((l) => l !== name && l.length < 160 && l.toLocaleLowerCase('tr').includes(name.toLocaleLowerCase('tr')) && !/^Trendyol Plus/.test(name));
      if (offer) out.push({ key: slug(name), heading: offer, text: text.slice(text.indexOf(last) + last.length).trim() });
    }
    const count = visible('button, a, span, p, u').filter((e) => !e.children.length && /^Koşullar geçerlidir\.?$/.test(label(e))).length;
    for (let i = 0; i < count; i++) {
      const before = new Set(lines());
      visible('button, a, span, p, u').filter((e) => !e.children.length && /^Koşullar geçerlidir\.?$/.test(label(e)))[i]?.click();
      yield 900;
      const text = lines().filter((l) => !before.has(l)).join('\n');
      if (/kupon/i.test(text) && !out.some((o) => o.text === text)) {
        const percent = /%\d/.test(text);
        out.push({ key: percent ? 'kupon-yuzde' : 'kupon-tutar', heading: percent ? "Trendyol Plus'a özel ürünlerde kademeli indirim kuponu" : 'Trendyol Plus indirim kuponu', text });
      }
      const close = visible('[role=dialog] button, button[aria-label]').find((b) => /kapat|close/i.test(b.getAttribute('aria-label') ?? label(b)));
      if (close) close.click();
      else document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
      yield 500;
    }
    return out;
  }
}
