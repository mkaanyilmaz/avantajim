// Tarayıcıdan bağımsız kurallar. Yeni kaynak eklemek için SITES'a satır, manifest'e adres yeter.
const DAY = 86_400_000;

export const SITES = [
  {
    id: 'allianz', name: 'Allianz', everyDays: 7,
    lists: ['https://www.allianz.com.tr/tr_TR/allianz-365.html', 'https://www.allianz.com.tr/tr_TR/faaliyetlerimiz/kampanyalar.html'],
    detail: /^https:\/\/www\.allianz\.com\.tr\/tr_TR\/(allianz-365|faaliyetlerimiz\/kampanyalar)\/[^/]+\.html$/,
  },
  {
    id: 'paraf', name: 'Halkbank (Paraf)', everyDays: 1,
    lists: ['https://www.paraf.com.tr/tr/kampanyalar.html'],
    detail: /^https:\/\/www\.paraf\.com\.tr\/tr\/kampanyalar\/[^/]+\/[^/]+\.html$/,
  },
  {
    id: 'kuveytturk', name: 'Kuveyt Türk', everyDays: 1,
    lists: ['https://saglamkart.kuveytturk.com.tr/kampanyalar'],
    detail: /^https:\/\/saglamkart\.kuveytturk\.com\.tr\/kampanyalar\/[^/]+-\d+$/,
  },
  {
    id: 'denizbank', name: 'DenizBank', everyDays: 1,
    lists: ['https://www.denizbank.com/kampanya', 'https://www.denizbank.com/kampanya/kart-kampanyalari'],
    detail: /^https:\/\/www\.denizbank\.com\/kampanya\/[^/]+\/[^/]+$/,
  },
  // Bütün avantajlar tek sayfada: readers.js okur, her avantaj ayrı kayıt olur.
  { id: 'trendyol', name: 'Trendyol Plus', everyDays: 1, lists: ['https://ty-plus.trendyol.com/'], reader: 'readTrendyol', link: (key) => `https://www.trendyol.com/trendyolplus#${key}` },
  { id: 'hepsiburada', name: 'Hepsiburada Premium', everyDays: 1, lists: ['https://www.hepsiburada.com/premium'], reader: 'readHepsiburada', link: (key) => `https://www.hepsiburada.com/premium?kampanya=${key}` },
];

/**
 * Sayfa metinleri haftada bir yeniden okunur; arada yalnızca liste ve yeni kampanyalar açılır.
 * Ay değişince beklenmez: bankalar aynı adrese yeni ayın kampanyasını koyuyor.
 */
export const REREAD_DAYS = 7;

export function normalizeUrl(href) {
  try {
    const u = new URL(href);
    if (u.hostname === 'allianz.com.tr') u.hostname = 'www.allianz.com.tr';
    return u.protocol === 'https:' ? u.origin + u.pathname.replace(/\/$/, '') : null;
  } catch {
    return null;
  }
}

export function campaignLinks(site, hrefs) {
  const links = hrefs.filter((h) => !h.includes('?')).map(normalizeUrl);
  return [...new Set(links)].filter((l) => l && site.detail.test(l));
}

const month = (t) => { const d = new Date(t); return d.getFullYear() * 12 + d.getMonth(); };
export const linksToRead = (links, readAt, now) =>
  links.filter((l) => !(now - (readAt[l] ?? 0) < REREAD_DAYS * DAY) || month(readAt[l]) !== month(now));

// Bir saat pay: her gün aynı saatte açılan Chrome'da tarama güne kaymasın.
export const isDue = (site, lastTry, now) => !(now - (lastTry ?? 0) < site.everyDays * DAY - 3_600_000);

/** Bot doğrulama ekranı mı? Çözülmeye çalışılmaz, yalnızca tanınır. */
export const isChallenge = (p) =>
  p.textLength < 1500 && /just a moment|bir dakika|lütfen bekleyin|attention required|access denied|captcha/i.test(`${p.title} ${p.text}`);

/** Chrome'un indirme adresi sınırını aşmamak için dosyayı parçalara böler. */
export function chunkPages(pages, limit = 700_000) {
  const chunks = [[]];
  let size = 0;
  for (const p of pages) {
    const bytes = new TextEncoder().encode(JSON.stringify(p)).length;
    if (size && size + bytes > limit) { chunks.push([]); size = 0; }
    chunks.at(-1).push(p);
    size += bytes;
  }
  return chunks;
}

export function toDataUrl(value) {
  const bytes = new TextEncoder().encode(JSON.stringify(value));
  let s = '';
  for (let i = 0; i < bytes.length; i += 8192) s += String.fromCharCode(...bytes.subarray(i, i + 8192));
  return `data:application/json;base64,${btoa(s)}`;
}
