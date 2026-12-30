// Marka logolarını markanın kendi sitesindeki simgeden alır, küçültüp web/public/logos altına yazar.
// Kullanım: node web/logos.mjs            yalnızca eksikler
//           node web/logos.mjs --all      hepsini yeniden
// Site simge vermezse Google'ın açık simge önbelleğine bakılır; o da yoksa ekranda markanın baş harfi görünür.
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import sharp from 'sharp';

const at = (p) => new URL(p, import.meta.url);
const OUT = at('./public/logos/');
const SIZE = 96;
const HEADERS = { 'user-agent': 'Mozilla/5.0 (compatible; logo-fetch/1.0)', 'accept-language': 'tr' };
const get = (url) => fetch(url, { headers: HEADERS, signal: AbortSignal.timeout(9000) });

/** .ico içindeki en büyük resmi sharp'ın okuyacağı hâle getirir. */
function fromIco(b) {
  let best = null;
  for (let i = 0; i < b.readUInt16LE(4); i++) {
    const e = 6 + i * 16;
    const it = { w: b[e] || 256, bits: b.readUInt16LE(e + 6), size: b.readUInt32LE(e + 8), off: b.readUInt32LE(e + 12) };
    if (!best || it.w > best.w || (it.w === best.w && it.bits > best.bits)) best = it;
  }
  const d = b.subarray(best.off, best.off + best.size);
  if (d.readUInt32BE(0) === 0x89504e47) return sharp(d);
  const [w, h, bits] = [d.readInt32LE(4), d.readInt32LE(8) / 2, d.readUInt16LE(14)];
  if (bits !== 32 && bits !== 24) return null;
  const [n, start] = [bits / 8, d.readUInt32LE(0)];
  const row = Math.ceil((w * n) / 4) * 4;
  const raw = Buffer.alloc(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const s = start + (h - 1 - y) * row + x * n;
    raw.set([d[s + 2], d[s + 1], d[s], n === 4 ? d[s + 3] : 255], (y * w + x) * 4);
  }
  return sharp(raw, { raw: { width: w, height: h, channels: 4 } });
}

async function load(url) {
  const r = await get(url);
  if (!r.ok) return null;
  const b = Buffer.from(await r.arrayBuffer());
  const svg = b.subarray(0, 600).toString().includes('<svg');
  const img = b.length > 22 && b.readUInt32LE(0) === 0x00010000 ? fromIco(b) : sharp(b, svg ? { density: 300 } : {});
  if (!img) return null;
  const png = await img.png().toBuffer();
  const { width: w, height: h } = await sharp(png).metadata();
  return Math.max(w, h) / Math.min(w, h) > 1.3 ? null : { url, png, w: svg ? 512 : Math.min(w, h) };
}

async function candidates(domain) {
  const r = await get(`https://www.${domain}/`).catch(() => null) ?? await get(`https://${domain}/`);
  if (!r.ok) return { list: [], title: `HTTP ${r.status}` };
  const html = await r.text();
  const attr = (tag, name) => tag.match(new RegExp(`\\b${name}\\s*=\\s*(?:"([^"]*)"|'([^']*)'|([^\\s>]+))`, 'i'))?.slice(1).find(Boolean) ?? '';
  const links = [...html.matchAll(/<link\b[^>]*>/gi)].map((m) => m[0]).filter((t) => /icon/i.test(attr(t, 'rel')) && !/mask/i.test(attr(t, 'rel')) && attr(t, 'href'))
    .map((t) => ({ url: new URL(attr(t, 'href').replace(/&amp;/g, '&'), r.url).href, size: parseInt(attr(t, 'sizes')) || (/apple/i.test(attr(t, 'rel')) ? 150 : 20) }))
    .sort((a, b) => b.size - a.size).map((x) => x.url);
  return { title: html.match(/<title[^>]*>([^<]*)/i)?.[1].trim().slice(0, 70) ?? '', list: [...new Set([...links.slice(0, 4), new URL('/apple-touch-icon.png', r.url).href, new URL('/favicon.ico', r.url).href])] };
}

/** Kenar boşluğunu kırpar; beyaz logo beyaz zeminde kaybolmasın diye koyu zemine koyar. */
async function tile(png) {
  let img = png;
  try { img = await sharp(png).trim({ threshold: 12 }).png().toBuffer(); } catch { /* tek renk */ }
  const flat = await sharp(img).flatten({ background: '#fff' }).stats();
  const lost = flat.channels.every((c) => c.mean > 235 && c.stdev < 30) && !(await sharp(img).stats()).isOpaque;
  return sharp(img).resize(SIZE, SIZE, { fit: 'contain', background: lost ? '#151515' : '#fff' }).flatten({ background: lost ? '#151515' : '#fff' }).webp({ quality: 82 }).toBuffer();
}

async function find(domain) {
  const { list, title } = await candidates(domain).catch((e) => ({ list: [], title: `açılmadı (${e.cause?.code ?? e.name})` }));
  const found = (await Promise.all(list.map((u) => load(u).catch(() => null)))).filter(Boolean).sort((a, b) => b.w - a.w);
  let best = found[0];
  if (!best || best.w < 48) {
    const g = await load(`https://www.google.com/s2/favicons?domain=${domain}&sz=128`).catch(() => null);
    if (g && g.w > (best?.w ?? 15)) best = g;
  }
  return best && { image: await tile(best.png), w: best.w, title, from: new URL(best.url).host };
}

mkdirSync(OUT, { recursive: true });
const rows = readFileSync(at('./logo-sites.txt'), 'utf8').split(/\r?\n/).filter((l) => l && !l.startsWith('#')).map((l) => l.split('=')).map(([ids, domain]) => ({ ids: ids.split(','), domain }));
const todo = rows.filter((r) => process.argv.includes('--all') || r.ids.some((id) => !existsSync(new URL(`${id}.webp`, OUT))));
await Promise.all(Array.from({ length: 24 }, async () => {
  for (let r = todo.shift(); r; r = todo.shift()) {
    const logo = await find(r.domain).catch((e) => console.log('HATA', r.domain, e.message));
    if (logo) for (const id of r.ids) writeFileSync(new URL(`${id}.webp`, OUT), logo.image);
    console.log([r.ids[0], r.domain, logo ? `${logo.w}px` : 'YOK', logo?.from ?? '', logo?.title ?? ''].join(' | '));
  }
}));
const known = new Set(rows.flatMap((r) => r.ids));
for (const f of readdirSync(OUT)) if (!known.has(f.slice(0, -5))) rmSync(new URL(f, OUT)); // listeden çıkarılan
// Ekran yalnızca var olan dosyayı ister.
writeFileSync(at('../data/site/logos.json'), `${JSON.stringify(readdirSync(OUT).filter((f) => f.endsWith('.webp')).map((f) => f.slice(0, -5)).sort(), null, 1)}\n`);
process.exit();
