import { describe, expect, it } from 'vitest';
import { browse, headline, type Filter } from '../src/lib/browse';
import type { Campaign } from '../src/lib/engine';

const all: Filter = { text: '', banks: null, categories: null, kinds: null };
const make = (id: string, more: Record<string, unknown> = {}, kind = 'discount', tier: Record<string, number> = { amount: 100 }) => ({
  id, title: id, bank: 'TEB', benefit: { kind, tiers: [{ min_amount: 500, max_amount: null, ...tier }], max_total: null },
  scope: { merchants: [], categories: ['market'], all_merchants: false, channels: ['store'] }, starts_on: null, ends_on: '2027-01-31', ...more,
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
