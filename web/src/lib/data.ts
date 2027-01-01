import campaignFile from '../../../data/site/campaigns.json';
import cardFile from '../../../data/site/cards.json';
import membershipFile from '../../../data/site/memberships.json';
import merchantFile from '../../../data/site/merchants.json';
import type { BenefitKind, Campaign, OwnedCard, PaymentMethod, Place } from './engine';

export const campaigns = campaignFile.campaigns as unknown as Campaign[];
/** Kaynak başına son toplama günü */
export const updated = campaignFile.updated as Record<string, string>;
export const merchants = merchantFile as { id: string; name: string; category: string }[];

/** Listede olmayan bankaların TROY kartları için: TROY kampanyaları banka ayırmıyor. */
export const OTHER_TROY = 'other-troy';
export const cards: { id: string; bank: string; name: string }[] = [
  ...cardFile,
  { id: OTHER_TROY, bank: 'Diğer bankalar', name: 'TROY logolu kart' },
];
export const cardName = (id: string) => cards.find((c) => c.id === id)?.name ?? id;

/** TROY logolu basılmayan kartlar */
export const NEVER_TROY = new Set([
  'garanti-bonus-amex', 'garanti-amex', 'garanti-shop-fly', 'garanti-miles-smiles', 'teb-infinite', 'teb-signature',
  'kt-ozel', 'deniz-isletme',
]);

export const AKBANK_LEVELS = [
  { id: 'none', name: 'Kullanmıyorum', memberships: [] as string[] },
  { id: 'mobil', name: 'Seviyem yok', memberships: ['akbank-mobil'] },
  { id: 'baslangic', name: 'Başlangıç', memberships: ['akbank-mobil', 'mobilin-akbanklisi-baslangic'] },
  { id: 'bronz', name: 'Bronz', memberships: ['akbank-mobil', 'mobilin-akbanklisi-bronz'] },
  { id: 'gumus', name: 'Gümüş', memberships: ['akbank-mobil', 'mobilin-akbanklisi-gumus'] },
  { id: 'altin', name: 'Altın', memberships: ['akbank-mobil', 'mobilin-akbanklisi-altin'] },
];

export const ALLIANZ_LEVELS = [
  { id: 'none', name: 'Üye değilim', memberships: [] as string[] },
  { id: 'uye', name: 'Seviyemi bilmiyorum', memberships: ['allianz-365'] },
  { id: 'bronze', name: 'Bronze', memberships: ['allianz-365', 'allianz-365-bronze'] },
  { id: 'silver', name: 'Silver', memberships: ['allianz-365', 'allianz-365-silver'] },
  { id: 'gold', name: 'Gold', memberships: ['allianz-365', 'allianz-365-gold'] },
  { id: 'platinum', name: 'Platinum', memberships: ['allianz-365', 'allianz-365-platinum'] },
];

/** Tarayıcıda saklanan seçimler */
export interface Saved { cards: OwnedCard[]; akbank: string; allianz: string; avansas: boolean; mobildeniz: boolean; cepteteb: boolean; trendyolPlus: boolean; hepsiburadaPremium: boolean; ayinEnparalisi: boolean; hopi: boolean; chippin: boolean }
export const EMPTY: Saved = { cards: [], akbank: 'none', allianz: 'none', avansas: false, mobildeniz: false, cepteteb: false, trendyolPlus: false, hepsiburadaPremium: false, ayinEnparalisi: false, hopi: false, chippin: false };

export const membershipsOf = (w: Saved): string[] => [
  ...(AKBANK_LEVELS.find((l) => l.id === w.akbank)?.memberships ?? []),
  ...(ALLIANZ_LEVELS.find((l) => l.id === w.allianz)?.memberships ?? []),
  ...(w.avansas ? ['avansas-kurumsal'] : []),
  ...(w.mobildeniz ? ['mobildeniz'] : []),
  ...(w.cepteteb ? ['cepteteb'] : []),
  ...(w.trendyolPlus ? ['trendyol-plus'] : []),
  ...(w.hepsiburadaPremium ? ['hepsiburada-premium'] : []),
  ...(w.ayinEnparalisi ? ['ayin-enparalisi'] : []),
  ...(w.hopi ? ['hopi'] : []),
  ...(w.chippin ? ['chippin'] : []),
];
export const membershipName = (id: string) => membershipFile.find((m) => m.id === id)?.name ?? id;

export const CATEGORY_NAMES: Record<string, string> = {
  market: 'Market', restoran: 'Restoran, kafe', giyim: 'Giyim, ayakkabı', kozmetik: 'Kozmetik', elektronik: 'Elektronik',
  'beyaz-esya': 'Beyaz eşya', akaryakit: 'Akaryakıt', kuafor: 'Kuaför, bakım', oyuncak: 'Oyuncak', ev: 'Ev', spor: 'Spor',
  'kitap-kirtasiye': 'Kitap, kırtasiye', 'arac-kiralama': 'Araç kiralama', 'elektrikli-sarj': 'Elektrikli araç şarjı',
  'e-ticaret': 'Alışveriş sitesi', cicek: 'Çiçek', 'evcil-hayvan': 'Evcil hayvan', seyahat: 'Seyahat', hediye: 'Hediye', gida: 'Gıda',
  optik: 'Optik', 'saat-taki': 'Saat, takı', 'yapi-market': 'Yapı marketi', bebek: 'Bebek, çocuk', otomotiv: 'Otomotiv, lastik',
  egitim: 'Eğitim', eglence: 'Eğlence, kültür', otopark: 'Otopark', dijital: 'Dijital üyelik', saglik: 'Sağlık', ulasim: 'Şehir içi ulaşım',
  ucak: 'Uçak bileti', 'yurt-disi': 'Yurt dışı harcama', diger: 'Diğer',
};

export interface PlaceOption extends Place { key: string; label: string; hint: string }

const sectors = [...new Set(campaigns.flatMap((c) => c.scope.categories))];
export const places: PlaceOption[] = [
  ...merchants
    .map((m) => ({ key: m.id, label: m.name, hint: CATEGORY_NAMES[m.category] ?? '', merchantId: m.id, category: m.category }))
    .sort((a, b) => a.label.localeCompare(b.label, 'tr')),
  ...sectors.map((s) => ({ key: `sektor-${s}`, label: CATEGORY_NAMES[s] ?? s, hint: 'Tüm sektör', merchantId: null, category: s })),
];

export const normalize = (s: string) =>
  s.toLocaleLowerCase('tr-TR').normalize('NFKD').replace(/\p{Diacritic}/gu, '').replace(/ı/g, 'i').replace(/[^a-z0-9]/g, '');

export const KIND_LABEL: Record<BenefitKind, string> = {
  discount: 'Anında indirim',
  statement_credit: 'Karta sonradan indirim',
  bonus: 'Bonus',
  chip_para: 'Chip-para',
  points: 'Puan',
  store_bonus: 'Yalnızca bu markada geçen bonus',
  installment: 'Taksit',
  perk: 'Ayrıcalık',
};

export const METHOD_LABEL: Record<PaymentMethod, string> = {
  garantipay: 'GarantiPay',
  bonusflas: 'BonusFlaş',
  mobile_contactless_or_qr: 'mobil temassız veya QR',
  mobile_contactless: 'telefonla temassız',
  juzdan_qr: 'Juzdan QR',
  teb_qr: 'CEPTETEB karekod',
  chippin: 'Chippin',
};

const money = new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 2 });
export const tl = (n: number) => `${money.format(n)} TL`;

export const formatDate = (iso: string) =>
  new Date(`${iso}T12:00:00Z`).toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', timeZone: 'UTC' });

const daysUntil = (iso: string, today: string) => Math.round((Date.parse(iso) - Date.parse(today)) / 86_400_000);
/** Bitiş tarihi; altı aydan uzaksa yılıyla, yoksa gelecek yılın 31 Aralık'ı bu yılınki sanılır. */
export const endDate = (iso: string, today: string) => formatDate(iso) + (daysUntil(iso, today) > 180 ? ` ${iso.slice(0, 4)}` : '');
/** Bitişe kalan süre: "bugün bitiyor", "yarın bitiyor", "3 gün kaldı"; bir haftadan uzaksa "son gün 31 Ocak" */
export function endsText(iso: string, today: string): string {
  const days = daysUntil(iso, today);
  if (days === 0) return 'bugün bitiyor';
  if (days === 1) return 'yarın bitiyor';
  return days > 1 && days <= 7 ? `${days} gün kaldı` : `son gün ${endDate(iso, today)}`;
}

const NEW_DAYS = 3;
/** Siteye son üç günde girdi ya da son üç günde başladı. */
export function isNew(c: Campaign, today: string): boolean {
  const since = [c.added_on ?? '', c.starts_on ?? ''].sort()[1];
  const age = since ? daysUntil(today, since) : NEW_DAYS;
  return age >= 0 && age < NEW_DAYS;
}

export const todayInIstanbul = () => new Date().toLocaleDateString('sv-SE', { timeZone: 'Europe/Istanbul' });
