import { describe, expect, it } from 'vitest';
import { quickStores, storeById } from '../src/lib/quick';
import { browse, groupOf, headline, type Filter } from '../src/lib/browse';
import type { Campaign } from '../src/lib/engine';
import { endsText, isNew } from '../src/lib/data';
import { findOffers } from '../src/lib/engine';

const all: Filter = { text: '', banks: null, categories: null, kinds: null };
const make = (id: string, more: Record<string, unknown> = {}, kind = 'discount', tier: Record<string, number> = { amount: 100 }) => ({
  id, title: id, bank: 'TEB', benefit: { kind, tiers: [{ min_amount: 500, max_amount: null, ...tier }], max_total: null },
  scope: { merchants: [], categories: ['market'], all_merchants: false, channels: ['store'] }, starts_on: null, ends_on: '2027-01-31', review: { status: 'ready', issues: [] }, ...more,
}) as unknown as Campaign;
const ids = (list: Campaign[], f: Partial<Filter> = {}) => browse(list, { ...all, ...f }, '2027-01-02').map((c) => c.id);

describe('tüm kampanyalar', () => {
  it('biten ve başlamamış kampanyayı göstermez', () => {
    expect(ids([make('a', { ends_on: '2027-01-01' }), make('b', { starts_on: '2027-01-03' }), make('c')])).toEqual(['c']);
  });
  it('bitişi yakın olanı öne, tarihi bilinmeyeni sona koyar', () => {
    expect(ids([make('a', { ends_on: null }), make('b'), make('c', { ends_on: '2027-01-05' })])).toEqual(['c', 'b', 'a']);
  });
  it('banka, sektör ve kazanç türüne göre süzer', () => {
    const list = [make('a'), make('b', { bank: 'Akbank' }), make('c', {}, 'installment', { installments: 6 })];
    expect(ids(list, { banks: ['Akbank'] })).toEqual(['b']);
    expect(ids(list, { kinds: ['taksit'] })).toEqual(['c']);
    expect(ids(list, { categories: ['giyim'] })).toEqual([]);
    expect(ids(list, { banks: ['Akbank', 'TEB'] })).toHaveLength(3);
    expect(ids(list, { banks: [] })).toEqual([]);
  });
  it('Türkçe harfe ve kelime sırasına bakmadan arar', () => {
    expect(ids([make('Şok: 75 TL indirim')], { text: 'teb SOK' })).toEqual(['Şok: 75 TL indirim']);
  });
  it('kazancı kısa yazar', () => {
    expect([make('a'), make('b', {}, 'discount', { percent: 10 }), make('c', {}, 'installment', { installments: 6 }), make('d', {}, 'perk')].map(headline))
      .toEqual(['100 TL', '%10', '6 taksit', 'Ayrıcalık']);
  });
});

it('siteye yeni giren ya da yeni başlayan kampanya üç gün yeni sayılır', () => {
  const on = (more: Record<string, unknown>) => isNew(make('a', more), '2027-01-03');
  expect([on({}), on({ added_on: '2027-01-03' }), on({ added_on: '2027-01-01' }), on({ added_on: '2026-12-31' })]).toEqual([false, true, true, false]);
  expect([on({ added_on: '2026-12-20', starts_on: '2027-01-01' }), on({ starts_on: '2026-12-01' })]).toEqual([true, false]);
});

it('mağazaya bağlı olmayan ayrıcalık başlayınca listede görünür, mağaza aramasına karışmaz', () => {
  const promise = make('soz', {
    starts_on: '2027-01-10', ends_on: '2027-02-28', scope: { merchants: [], categories: [], all_merchants: true, channels: ['store', 'online'] },
    eligibility: { any_card: ['teb-maximum'], networks: [], any_membership: [] },
    participation: { required: true, channel: 'CEPTETEB Mobil', sms: null, code: null, paid_for: null },
  }, 'perk');
  expect([browse([promise], all, '2027-01-09').length, browse([promise], all, '2027-01-10').length]).toEqual([0, 1]);
  const wallet = { cards: [{ id: 'teb-maximum', troy: false }], memberships: [] };
  expect(findOffers([promise], { place: { merchantId: 'pelit', category: 'restoran' }, amount: 1000, channel: null, today: '2027-01-15', wallet }).perks).toEqual([]);
});

describe('hızlı marka seçimi', () => {
  const scope = (merchants: string[], categories: string[] = [], all_merchants = false) => ({ scope: { merchants, categories, all_merchants, channels: ['store'] } });
  it('mağazanın kendi kampanyasını başa, sektör ve genel kampanyayı arkaya koyar', () => {
    const list = [
      make('sektor', { ...scope([], ['giyim']), ends_on: '2027-01-03' }), make('genel', { ...scope([], [], true), ends_on: '2027-01-04' }),
      make('boyner', scope(['boyner'])), make('migros', scope(['migros'])), make('market', scope([], ['market'])), make('soz', scope([], [], true), 'perk'),
    ];
    expect(ids(list, { store: { merchantId: 'boyner', category: 'giyim' } })).toEqual(['boyner', 'sektor', 'genel']);
  });
  it('mağazanın kendi kampanyasını bankanınkinden ayırır, belirsiz olanı ve taksiti geriye koyar', () => {
    const hb = { merchantId: 'hepsiburada', category: 'alisveris-sitesi' };
    const list = [
      make('mesajla', { ...scope(['amazon', 'hepsiburada']), ends_on: '2027-01-03', review: { status: 'needs_review', issues: [] } }),
      make('taksit', { ...scope(['hepsiburada']), ends_on: '2027-01-03' }, 'installment', { installments: 6 }),
      make('bonus', scope(['hepsiburada'])), make('premium', { ...scope(['hepsiburada']), bank: 'Hepsiburada Premium', ends_on: null }),
    ];
    expect(ids(list, { store: hb })).toEqual(['premium', 'bonus', 'taksit', 'mesajla']);
    expect(list.map((c) => groupOf(c, hb))).toEqual(['named', 'named', 'named', 'store']);
  });
  it('kullanılan marka öne geçer, bilinmeyen kimlik atlanır', () => {
    expect(quickStores()).toHaveLength(8);
    expect(quickStores({ pelit: 1, ikea: 3, 'yok-boyle': 9 }).slice(0, 2).map((s) => s.merchantId)).toEqual(['ikea', 'pelit']);
    expect([storeById('yok-boyle'), storeById(null)]).toEqual([null, null]);
  });
});

describe('bitiş yazısı', () => {
  it('yakın bitişi gün olarak, uzağı tarihle yazar', () => {
    const on = (iso: string) => endsText(iso, '2026-12-30');
    expect(['2026-12-30', '2026-12-31', '2027-01-02', '2027-01-06', '2027-01-07', '2027-12-31'].map(on))
      .toEqual(['bugün bitiyor', 'yarın bitiyor', '3 gün kaldı', '7 gün kaldı', 'son gün 7 Ocak', 'son gün 31 Aralık 2027']);
  });
});
