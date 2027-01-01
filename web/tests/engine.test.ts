import { describe, expect, it } from 'vitest';
import { CATEGORY_NAMES, normalize } from '../src/lib/data';
import { findOffers, rewardFor, type Campaign, type OwnedCard, type Query } from '../src/lib/engine';
// Kampanyalar her gün değişir; hesap kuralları 30 Aralık 2026'da dondurulmuş veriyle sınanır.
import frozen from './fixtures/campaigns.json';
import merchants from './fixtures/merchants.json';

const campaigns = frozen.campaigns as unknown as Campaign[];

const get = (id: string) => campaigns.find((c) => c.id === id)!;
const card = (id: string, troy = false): OwnedCard => ({ id, troy });
const query = (merchantId: string, amount: number, cards: OwnedCard[], more: Partial<Query> = {}): Query => ({
  place: { merchantId, category: merchants.find((m) => m.id === merchantId)!.category },
  amount, channel: null, wallet: { cards, memberships: [] }, today: '2026-12-29', ...more,
});
const ids = (list: { campaign: { id: string } }[]) => list.map((o) => o.campaign.id);

describe('kazanç hesabı', () => {
  it('alt limitin altında kazanç yok, limitte var', () => {
    expect(rewardFor(get('3d805a'), 7499.99)).toBe(0);
    expect(rewardFor(get('3d805a'), 7500)).toBe(1000);
  });
  it('kademeyi tutara göre seçer', () => {
    const c = get('596028');
    expect([14999, 15000, 30000, 50000, 90000].map((a) => rewardFor(c, a))).toEqual([0, 500, 800, 1250, 1250]);
  });
  it('kademeler arasındaki kuruş boşluğunda alt kademeyi verir', () => {
    expect(rewardFor(get('dfceda'), 19999.5)).toBe(400);
  });
  it('yüzdeyi üst limitle keser', () => {
    expect(rewardFor(get('538eed'), 1000)).toBe(150);
    expect(rewardFor(get('538eed'), 5000)).toBe(250);
  });
});

describe('arama', () => {
  it('Boyner 7.500 TL: en kazançlıyı başa koyar, taksiti ayrı gösterir', () => {
    const r = findOffers(campaigns, query('boyner', 7500, [card('garanti-bonus')]));
    expect(ids(r.now)).toEqual(['3d805a', '7f9823', '563d63', '962e8b', 'debd00']);
    expect(r.now[3].viaCategory).toBe(true);
    expect(ids(r.installments)).toContain('bd67db');
  });
  it('kanal seçimi internet kampanyalarını eler', () => {
    const r = findOffers(campaigns, query('boyner', 7500, [card('garanti-bonus')], { channel: 'store' }));
    expect(ids(r.now)).not.toContain('7f9823');
  });
  it('kartlardan biri yeter; hiçbiri yoksa ayrı listeye düşer', () => {
    expect(ids(findOffers(campaigns, query('puma', 5000, [card('garanti-flexi')])).now)).toContain('cb2d58');
    const none = findOffers(campaigns, query('puma', 5000, [card('teb-bonus')]));
    expect(none.now).toEqual([]);
    expect(ids(none.notOwned)).toContain('cb2d58');
  });
  it('TROY kampanyası banka ayırmaz ama TROY logosu ister', () => {
    expect(ids(findOffers(campaigns, query('getir', 750, [card('teb-bonus', true)])).now)).toContain('bc7ae2');
    expect(ids(findOffers(campaigns, query('getir', 750, [card('teb-bonus')])).now)).not.toContain('bc7ae2');
  });
  it('TROY kampanyasında Garanti şartı varsa başka bankanın TROY kartı yetmez', () => {
    expect(findOffers(campaigns, query('dr', 1000, [card('teb-bonus', true)])).now).toEqual([]);
    expect(ids(findOffers(campaigns, query('dr', 1000, [card('garanti-bonus', true)])).now)).toEqual(['0958f5']);
  });
  it('Akbank seviyesi yalnızca kendi kampanyasını açar', () => {
    const r = findOffers(campaigns, query('tefal', 1000, [], { wallet: { cards: [], memberships: ['akbank-mobil', 'mobilin-akbanklisi-gumus'] } }));
    expect(ids(r.now)).toEqual(['626dcd']);
    expect(r.now[0].value).toBe(200);
  });
  it('sepet üst sınırını aşınca kampanya düşer', () => {
    const wallet = { cards: [], memberships: ['mobilin-akbanklisi-altin'] };
    expect(findOffers(campaigns, query('tefal', 50001, [], { wallet })).now).toEqual([]);
  });
  it('ilk harcamaya ödül vermeyen ve çok alışveriş isteyenler "sonra" listesinde', () => {
    const market = { place: { merchantId: null, category: 'market' } };
    expect(ids(findOffers(campaigns, query('migros', 3000, [card('teb-bonus')], market)).later)).toEqual(['baa768']);
    expect(ids(findOffers(campaigns, query('totalenergies', 1600, [card('teb-bonus')])).later)).toEqual(['148902']);
  });
  it('ücretli katılımı düşer; ücretsiz kart varsa düşmez', () => {
    const value = (cards: OwnedCard[]) => findOffers(campaigns, query('jumbo', 5000, cards)).now[0].value;
    expect(value([card('garanti-flexi')])).toBe(455.01);
    expect(value([card('garanti-flexi'), card('garanti-bonus')])).toBe(500);
  });
  it('ek ödeme yöntemi ödülü toplam limiti aşmaz', () => {
    const o = findOffers(campaigns, query('ozdilekteyim', 4000, [card('garanti-bonus')])).now.find((x) => x.campaign.id === 'b874d2')!;
    expect([o.value, o.extraValue]).toEqual([400, 25]);
  });
  it('alt limite az kalanı gösterir', () => {
    const r = findOffers(campaigns, query('puma', 4500, [card('garanti-bonus')]));
    expect(r.nearMiss.find((o) => o.campaign.id === 'cb2d58')?.gap).toBe(500);
  });
  it('bitiş günü geçerli, ertesi gün süresi dolmuş', () => {
    const cards = [card('garanti-bonus')];
    expect(ids(findOffers(campaigns, query('puma', 5000, cards, { today: '2026-12-31' })).now)).toContain('cb2d58');
    const after = findOffers(campaigns, query('puma', 5000, cards, { today: '2027-01-01' }));
    expect(after.now).toEqual([]);
    expect(after.expired.map((c) => c.id)).toContain('cb2d58');
  });
  it('her kampanyaya en az bir yerden ulaşılır', () => {
    const places = [...merchants.map((m) => ({ merchantId: m.id, category: m.category })), ...Object.keys(CATEGORY_NAMES).map((c) => ({ merchantId: '', category: c }))];
    const reachable = new Set(places.flatMap((p) => campaigns.filter((c) =>
      c.scope.all_merchants || c.scope.merchants.includes(p.merchantId ?? '') || c.scope.categories.includes(p.category ?? '')).map((c) => c.id)));
    expect(reachable.size).toBe(campaigns.length);
  });
});

describe('tarayıcıyla toplanan kampanyalar', () => {
  const titled = (list: { campaign: { title: string } }[]) => list.map((o) => o.campaign.title);
  const allianz = (level: string) => ({ wallet: { cards: [], memberships: ['allianz-365', ...(level ? [`allianz-365-${level}`] : [])] } });

  it('Paraf Premium ile Paraf Platinum indirimi karışmaz', () => {
    const value = (id: string) => findOffers(campaigns, query('pelit', 2000, [card(id)])).now[0]?.value;
    expect([value('paraf-premium'), value('paraf-platinum'), value('paraf')]).toEqual([400, 200, undefined]);
  });
  it('Allianz 365 seviyesine göre Migros hediye kodu', () => {
    const value = (l: string) => findOffers(campaigns, query('migros', 1000, [], allianz(l))).now[0]?.value;
    expect([value('platinum'), value('gold'), value('silver'), value('')]).toEqual([300, 200, undefined, undefined]);
  });
  it('tutarı olmayan ayrıcalık sıralamaya girmez, tutar yazılmadan da görünür', () => {
    const r = findOffers(campaigns, query('ispark', 0, [], allianz('')));
    expect(titled(r.perks)[0]).toMatch(/^İSPARK/);
    expect(r.now).toEqual([]);
  });
  it('toplam harcama kampanyası tek alışverişte "sonra" listesine düşer', () => {
    const at = (amount: number) => findOffers(campaigns, query('a101', amount, [card('paraf')]));
    const cumulative = campaigns.find((c) => c.benefit.cumulative && c.scope.categories.includes('market'))!;
    expect(ids(at(5000).later)).toContain(cumulative.id);
    expect(ids(at(30000).now)).toContain(cumulative.id);
  });
  it('her yerde geçen, ayda çok alışveriş isteyen kart sende yoksa önerilmez', () => {
    const base = campaigns.find((c) => c.benefit.tiers[0].percent)!;
    const c: Campaign = { ...base, scope: { merchants: [], categories: [], all_merchants: true, channels: ['store', 'online'] },
      eligibility: { any_card: ['enpara-encard-genc'], networks: [], any_membership: [] }, starts_on: null, ends_on: null,
      benefit: { ...base.benefit, tiers: [{ min_amount: 0, max_amount: null, percent: 10 }], max_total: 500, max_cart_amount: null, purchases_required: 10, first_purchase_excluded: false, period: 'month' } };
    expect(findOffers([c], query('a101', 1000, [])).notOwned).toEqual([]);
    expect(findOffers([c], query('a101', 1000, [card('enpara-encard-genc')])).later[0].value).toBe(100);
    const every: Campaign = { ...c, benefit: { ...c.benefit, purchases_required: 1 } };
    expect(findOffers([every], query('a101', 1000, [])).notOwned).toEqual([]);
    expect(findOffers([every], query('a101', 1000, [card('enpara-encard-genc')])).now[0].value).toBe(100);
    const sticker: Campaign = { ...every, benefit: { ...every.benefit, period: 'campaign' } };
    expect(findOffers([sticker], query('a101', 1000, [])).notOwned).toEqual([]);
    const floor: Campaign = { ...sticker, benefit: { ...sticker.benefit, tiers: [{ ...sticker.benefit.tiers[0], min_amount: 500 }] } };
    expect(findOffers([floor], query('a101', 1000, [])).notOwned).toHaveLength(1);
  });
  it('Mastercard kampanyası TROY logolu kartı kabul etmez', () => {
    const at = (troy: boolean) => titled(findOffers(campaigns, query('lc-waikiki', 3000, [card('paraf', troy)])).now);
    expect(at(false)).toContain('LC Waikiki: 500 TL indirim');
    expect(at(true)).not.toContain('LC Waikiki: 500 TL indirim');
  });
});

it('Türkçe arama harflerini eşler', () => {
  expect(normalize('Şok')).toBe('sok');
  expect(normalize('IKEA')).toBe(normalize('ikea'));
  expect(normalize('ÇİÇEKSEPETİ')).toBe('ciceksepeti');
});
