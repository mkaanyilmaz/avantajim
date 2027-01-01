import { expect, test } from 'vitest';
import { campaigns } from '../src/lib/data';
import type { Campaign } from '../src/lib/engine';
import { newYearPicks, PICKS, season } from '../src/lib/newyear';

const make = (id: string, over: { bank?: string; min?: number; amount?: number; starts?: string | null; store?: string; cards?: string[]; benefit?: object; notes?: string[] } = {}): Campaign => ({
  id, title: id, bank: over.bank ?? id,
  benefit: { kind: 'bonus', tiers: [{ min_amount: over.min ?? 5000, max_amount: null, amount: over.amount ?? 500 }], max_total: null, max_uses: 1, period: 'campaign', first_purchase_excluded: false, purchases_required: 1, max_cart_amount: null, extra: null, ...over.benefit },
  scope: { merchants: [over.store ?? id], categories: [], all_merchants: false, channels: ['store'] },
  eligibility: { any_card: over.cards ?? ['x'], networks: [], any_membership: [] }, payment_method: null,
  participation: { required: false, channel: null, sms: null, code: null, paid_for: null },
  starts_on: over.starts === undefined ? '2027-01-01' : over.starts, ends_on: '2027-01-31', sources: [], notes: over.notes ?? [], review: { status: 'ready', issues: [] },
});
const none = { cards: [], memberships: [] };
const ids = (list: Campaign[], wallet = none as Parameters<typeof newYearPicks>[1], today = '2027-01-01') => newYearPicks(list, wallet, today).map((c) => c.id);

test('dönem 15 Aralık ile 15 Ocak arasında açılır', () => {
  expect(season('2026-12-14')).toBeNull();
  expect(season('2026-12-15')).toEqual({ from: '2026-12-15', to: '2027-01-15' });
  expect(season('2027-01-15')).toEqual({ from: '2026-12-15', to: '2027-01-15' });
  expect(season('2027-01-16')).toBeNull();
  expect(ids([make('a')], none, '2027-01-16')).toEqual([]);
});

test('harcadığına göre çok kazandıran önce gelir', () => {
  expect(ids([make('az', { amount: 300 }), make('cok', { amount: 900 })])).toEqual(['cok', 'az']);
});

test('eski, koşullu ya da yaşa bağlı kampanya öne çıkmaz', () => {
  expect(ids([
    make('eski', { starts: '2026-11-01' }), make('tarihsiz', { starts: null }), make('gelecek', { starts: '2027-01-10' }), make('dorduncu', { benefit: { purchases_required: 4 } }),
    make('genc', { notes: ['Yalnızca 18-29 yaş arasındakilere.'] }), make('pahali', { min: 50_000, amount: 9000 }), make('kucuk', { min: 500, amount: 100 }), make('uygun'),
  ])).toEqual(['uygun']);
});

test('sende olan karta uyan önce gelir, aynı mağaza yinelenmez, bir banka listeyi doldurmaz', () => {
  const wallet = { cards: [{ id: 'bende', troy: false }], memberships: [] };
  expect(ids([make('a', { amount: 900 }), make('b', { cards: ['bende'], amount: 400 })], wallet)).toEqual(['b', 'a']);
  expect(ids([make('a', { store: 's', amount: 900 }), make('b', { store: 's' })])).toEqual(['a']);
  expect(ids(['a', 'b', 'c'].map((i) => make(i, { bank: 'X' })))).toHaveLength(2);
});

test('gerçek veride en fazla beş kampanya seçilir', () => {
  const picks = newYearPicks(campaigns, none, '2027-01-01');
  expect(picks.length).toBeLessThanOrEqual(PICKS);
});
