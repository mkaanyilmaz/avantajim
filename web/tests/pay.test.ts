import { describe, expect, it } from 'vitest';
import type { Campaign, Offer } from '../src/lib/engine';
import { copyable, paySteps, payWith, rewardName, scopeName, smsLink } from '../src/lib/pay';

const offer = (cardIds: string[], more: Record<string, unknown> = {}, eligibility: Record<string, string[]> = {}) => ({
  cardIds, campaign: {
    title: 'Seçili alışveriş siteleri: 500 TL bonus', bank: 'Halkbank', benefit: { kind: 'points' }, payment_method: null, notes: [],
    eligibility: { any_card: ['paraf', 'garanti-bonus', 'teb-bonus'], networks: [], any_membership: [], ...eligibility }, ...more,
  } as unknown as Campaign,
}) as unknown as Offer;

describe('ödeme yolu', () => {
  it('sende olan kartı, yoksa geçerli kartları yazar', () => {
    expect(payWith(offer(['paraf']))).toBe('Paraf');
    expect(payWith(offer(['garanti-bonus', 'teb-bonus']))).toBe('Bonus veya TEB Bonus');
    expect(payWith(offer([]))).toBe('Paraf ve 2 kart daha');
    expect(payWith(offer([], {}, { any_card: [], networks: ['troy'] }))).toBe('TROY logolu kart');
  });
  it('kart istemeyen kampanyada üyeliği yazar, ödeme adımı uydurmaz', () => {
    const plus = offer(['paraf'], { bank: 'Trendyol Plus' }, { any_card: [], any_membership: ['trendyol-plus'] });
    expect([payWith(plus), paySteps(plus)]).toEqual(['Trendyol Plus', []]);
    expect(payWith(offer([], { bank: 'Allianz 365' }, { any_card: [], any_membership: ['allianz-365-gold', 'allianz-365-platinum'] }))).toBe('Allianz 365');
  });
  it('kazancı kaçırtacak koşulu adımlara koyar', () => {
    expect(paySteps(offer(['paraf'], { notes: ['Yalnızca taksitli ödemede geçerli.', 'Yalnızca uygulamada.', 'Başka not.'] })))
      .toEqual(['Paraf kartınla taksitli öde.', 'Yalnızca uygulamada.']);
    expect(paySteps(offer(['garanti-bonus'], { payment_method: 'garantipay' }))).toEqual(['Bonus kartınla GarantiPay ile öde.']);
    expect(paySteps(offer(['enpara-kredi']))).toEqual(['Enpara Kredi Kartı ile öde.']);
  });
  it('kazancın ve yerin adını yazar, aranan mağazayı yinelemez', () => {
    const c = offer(['paraf']).campaign;
    expect([rewardName(c), scopeName(c, 'Trendyol'), scopeName({ ...c, title: 'Boyner: 750 TL bonus' }, 'Boyner')]).toEqual(['ParafPara', 'Seçili alışveriş siteleri', null]);
  });
  it('SMS bağlantısını ve kopyalanacak kodu doğru ayırır', () => {
    expect(smsLink(['ONAY MRKT', '2848'])).toBe('sms:2848?&body=ONAY%20MRKT');
    expect(['TROY200', 'TRVISIN', 'Garanti40', "Akbank Mobil'den alınır", null].map(copyable)).toEqual(['TROY200', 'TRVISIN', 'Garanti40', null, null]);
  });
});
