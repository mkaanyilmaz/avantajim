import { describe, expect, it } from 'vitest';
import { installMode, isApple } from '../src/lib/install';

const day = 86_400_000;
const phone = { apple: true, installed: false, canPrompt: false, declinedAt: 0, now: 100 * day };

describe('ana ekrana ekleme sorusu', () => {
  it('iPhone ve iPad adımları, Android telefonun penceresini görür', () => {
    expect([installMode(phone), installMode({ ...phone, apple: false, canPrompt: true }), installMode({ ...phone, apple: false })]).toEqual(['steps', 'prompt', null]);
    expect([isApple('(iPhone; CPU iPhone OS 26_0) CriOS/143', 5), isApple('(Macintosh; Intel Mac OS X)', 5), isApple('(Macintosh; Intel Mac OS X)', 0), isApple('(Linux; Android 16)', 5)])
      .toEqual([true, true, false, false]);
  });
  it('eklenmişse sormaz, "Şimdi değil" denirse 30 gün bekler', () => {
    expect(installMode({ ...phone, installed: true })).toBe(null);
    expect([99, 71, 69].map((d) => installMode({ ...phone, declinedAt: d * day }))).toEqual([null, null, 'steps']);
  });
});
