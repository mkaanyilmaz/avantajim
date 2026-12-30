import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { SITES, campaignLinks, chunkPages, isChallenge, isDue, linksToRead, toDataUrl } from './lib.js';
import * as readers from './readers.js';

const site = (id) => SITES.find((s) => s.id === id);
const DAY = 86_400_000;

test('yalnızca kampanya ayrıntı bağlantılarını alır', () => {
  assert.deepEqual(campaignLinks(site('allianz'), [
    'https://allianz.com.tr/tr_TR/allianz-365/magly.html', 'https://www.allianz.com.tr/tr_TR/allianz-365/magly.html#a',
    'https://www.allianz.com.tr/tr_TR/allianz-365.html#platinum', 'https://biletinial.com/x', 'javascript://',
  ]), ['https://www.allianz.com.tr/tr_TR/allianz-365/magly.html']);
  assert.deepEqual(campaignLinks(site('paraf'), [
    'https://www.paraf.com.tr/tr/kampanyalar/market.html', 'https://www.paraf.com.tr/tr/kampanyalar/market/a.html',
    'https://www.paraf.com.tr/tr/gecmis-kampanyalar.html?pastcampaign=1',
  ]), ['https://www.paraf.com.tr/tr/kampanyalar/market/a.html']);
  assert.deepEqual(campaignLinks(site('kuveytturk'), [
    'https://saglamkart.kuveytturk.com.tr/kampanyalar/biten-kampanyalar', 'https://saglamkart.kuveytturk.com.tr/kampanyalar/a-31',
  ]), ['https://saglamkart.kuveytturk.com.tr/kampanyalar/a-31']);
  assert.deepEqual(campaignLinks(site('denizbank'), [
    'https://www.denizbank.com/kampanya/kart-kampanyalari', 'https://www.denizbank.com/kampanya/kart-kampanyalari/a/',
    'https://www.denizbank.com/kampanya/kart-kampanyalari/b?utm_source=x',
  ]), ['https://www.denizbank.com/kampanya/kart-kampanyalari/a']);
});
test('her listenin adresi için izin var', () => {
  const { host_permissions: hosts } = JSON.parse(readFileSync(new URL('./manifest.json', import.meta.url)));
  for (const l of SITES.flatMap((s) => s.lists)) assert.ok(hosts.includes(`${new URL(l).origin}/*`), l);
});
test('yeni ve bir haftadır okunmayan sayfaları seçer', () => {
  const now = 100 * DAY;
  assert.deepEqual(linksToRead(['a', 'b', 'c'], { a: now - DAY, b: now - 8 * DAY }, now), ['b', 'c']);
});
test('ay değişince bütün sayfaları yeniden okur', () => {
  const jan = new Date(2027, 0, 1, 9).getTime();
  assert.deepEqual(linksToRead(['a', 'b'], { a: new Date(2026, 11, 31, 20).getTime(), b: new Date(2027, 0, 1, 8).getTime() }, jan), ['a']);
});
test('zamanı gelen siteyi bulur', () => {
  const now = 100 * DAY;
  assert.equal(isDue(site('paraf'), undefined, now), true);
  assert.equal(isDue(site('paraf'), now - 2 * 3_600_000, now), false);
  assert.equal(isDue(site('allianz'), now - 2 * DAY, now), false);
  assert.equal(isDue(site('allianz'), now - 7 * DAY, now), true);
});
test('doğrulama ekranını tanır, uzun sayfayı karıştırmaz', () => {
  assert.equal(isChallenge({ title: 'Just a moment...', text: '', textLength: 0 }), true);
  assert.equal(isChallenge({ title: 'Kampanya', text: 'captcha', textLength: 4000 }), false);
});
test('büyük sonucu böler ve Türkçe harfleri korur', () => {
  const pages = Array.from({ length: 5 }, () => ({ text: 'ş'.repeat(100) }));
  assert.equal(chunkPages(pages, 450).flat().length, 5);
  assert.equal(chunkPages(pages, 450).length, 3);
  assert.equal(chunkPages([]).length, 1);
  assert.deepEqual(JSON.parse(Buffer.from(toDataUrl({ a: 'ğüşİ' }).split(',')[1], 'base64').toString()), { a: 'ğüşİ' });
});
test('tek sayfalık sitelerin okuyucusu ve adresi var', () => {
  const single = SITES.filter((s) => s.reader);
  assert.equal(single.length, 2);
  for (const s of single) {
    assert.equal(typeof readers[s.reader], 'function', s.id);
    assert.ok(s.link('a').startsWith('https://') && s.link('a') !== s.link('b'));
  }
});
test('sayfa okuyucuları kendi içinde beklemez', () => {
  // Chrome görünmeyen sekmedeki zamanlayıcıları dakikada bire düşürür; beklemeyi eklenti yapar.
  for (const s of SITES.filter((x) => x.reader)) assert.doesNotMatch(readers[s.reader].toString(), /setTimeout|await|requestAnimationFrame/, s.id);
});
