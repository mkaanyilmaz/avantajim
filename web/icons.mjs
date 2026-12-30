// Ana ekran simgelerini sekme simgesiyle aynı çizimden üretir: node icons.mjs
import sharp from 'sharp';

const svg = (scale) => Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" fill="#ffd60a"/>
<path transform="translate(16 16) scale(${scale}) translate(-16 -16)" d="M7 25 14 7h4l7 18" fill="none" stroke="#151515" stroke-width="4"/></svg>`);
// Telefon simgeyi daireye kırpabilir; "maskable" çizim bu yüzden daha küçük.
for (const [name, size, scale] of [['192', 192, 1], ['512', 512, 1], ['maskable-512', 512, 0.75], ['apple-touch-icon', 180, 0.85]]) {
  await sharp(svg(scale), { density: 1200 }).resize(size, size).png({ palette: true }).toFile(new URL(`public/icons/${name}.png`, import.meta.url).pathname.replace(/^\/(\w:)/, '$1'));
}
