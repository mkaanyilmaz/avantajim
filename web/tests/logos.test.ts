import { expect, test } from 'vitest';
import logos from '../../data/site/logos.json';
import { bankLogo } from '../src/components/Logo';
import { campaigns } from '../src/lib/data';

const files = Object.keys(import.meta.glob('../public/logos/*.webp')).map((f) => f.split('/').at(-1)!.replace('.webp', ''));

test('listedeki her logonun dosyası var, fazlası yok', () => {
  expect(files.sort()).toEqual([...logos].sort());
});
test('kurum adları logo adına doğru çevrilir', () => {
  const missing = [...new Set(campaigns.map((c) => c.bank))].filter((b) => !logos.includes(bankLogo(b)));
  expect(missing.sort()).toEqual(['DenizBank', 'Hepsiburada Premium', 'Trendyol Plus']);
});
