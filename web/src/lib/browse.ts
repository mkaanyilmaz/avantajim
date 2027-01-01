import { KIND_LABEL, merchants, normalize, tl } from './data';
import { matchPlace, type Campaign, type Place } from './engine';

export type Kind = 'para' | 'taksit' | 'ayricalik';
/** Seçilenler; null hepsi demektir, boş liste hiçbiri. */
export type Picked = string[] | null;
export interface Filter { text: string; banks: Picked; categories: Picked; kinds: Picked; store?: Place | null }
export const EVERYWHERE = 'her-yer';

const byId = new Map(merchants.map((m) => [m.id, m]));

export const kindOf = (c: Campaign): Kind =>
  c.benefit.kind === 'installment' ? 'taksit' : c.benefit.kind === 'perk' ? 'ayricalik' : 'para';

/** Kampanyanın geçerli olduğu sektörler: kendi sektörleri ve mağazalarının sektörleri */
export const categoriesOf = (c: Campaign): string[] =>
  c.scope.all_merchants ? [EVERYWHERE] : [...new Set([...c.scope.categories, ...c.scope.merchants.map((id) => byId.get(id)?.category ?? 'diger')])];

const has = (picked: Picked, values: string[]) => !picked || values.some((v) => picked.includes(v));

const searchText = (c: Campaign) => normalize([c.title, c.bank, ...c.scope.merchants.map((id) => byId.get(id)?.name ?? '')].join(' '));

/** Mağazanın adı kampanyada geçiyor; değilse sektöründen ya da her yerde geçerli olduğundan listededir. */
export const isOwn = (c: Campaign, store: Place) => !!store.merchantId && c.scope.merchants.includes(store.merchantId);

/** Kendi üyelik programıyla kampanya veren mağazalar; geri kalan kampanyaları bankalar ve başka üyelikler verir. */
export const GIVEN_BY: Record<string, string> = { 'Trendyol Plus': 'trendyol', 'Hepsiburada Premium': 'hepsiburada' };

/** Seçilen mağazaya göre kampanyanın yeri: mağazanın kendisi verir, mağazanın adı geçer ya da sektöründen gelir. */
export type Group = 'store' | 'named' | 'general';
export const GROUPS: Group[] = ['store', 'named', 'general'];
export const groupOf = (c: Campaign, store: Place): Group =>
  !isOwn(c, store) ? 'general' : GIVEN_BY[c.bank] === store.merchantId ? 'store' : 'named';

const KIND_ORDER: Kind[] = ['para', 'ayricalik', 'taksit'];
/** Mağaza seçiliyken sıra: grubu, herkese açık olması, kazanç türü. */
const storeOrder = (c: Campaign, store: Place) =>
  GROUPS.indexOf(groupOf(c, store)) * 100 + (c.review.status === 'needs_review' ? 10 : 0) + KIND_ORDER.indexOf(kindOf(c));

// Mağazaya bağlı olmayan ayrıcalık mağazanın kampanyası sayılmaz.
const inStore = (c: Campaign, store: Place) => !!matchPlace(c, store, null) && !(c.benefit.kind === 'perk' && c.scope.all_merchants);

/** Bugün geçerli olup filtreye uyanlar; bitişi yakın olan önce, son tarihi bilinmeyen en sonda. Mağaza seçiliyse önce grubuna göre dizilir. */
export function browse(campaigns: Campaign[], f: Filter, today: string): Campaign[] {
  const { store } = f;
  const words = f.text.split(/\s+/).map(normalize).filter(Boolean);
  return campaigns
    .filter((c) => (!c.starts_on || c.starts_on <= today) && (!c.ends_on || c.ends_on >= today))
    .filter((c) => !store || inStore(c, store))
    .filter((c) => has(f.banks, [c.bank]) && has(f.kinds, [kindOf(c)]) && has(f.categories, categoriesOf(c)))
    .filter((c) => { const t = words.length ? searchText(c) : ''; return words.every((w) => t.includes(w)); })
    .sort((a, b) => (store ? storeOrder(a, store) - storeOrder(b, store) : 0) || (a.ends_on ?? '9').localeCompare(b.ends_on ?? '9') || a.title.localeCompare(b.title, 'tr'));
}

/** Satırın alt yazısı: "Bonus, 5.000 TL ve üzeri" */
export const caption = (c: Campaign) => {
  const from = c.benefit.tiers[0].min_amount;
  return [KIND_LABEL[c.benefit.kind], from > 1 && `${tl(from)} ve üzeri`].filter(Boolean).join(', ');
};

/** Satır başındaki kısa kazanç: "%10", "1.500 TL", "6 taksit" */
export function headline(c: Campaign): string {
  const top = c.benefit.tiers[c.benefit.tiers.length - 1];
  if (c.benefit.kind === 'perk') return 'Ayrıcalık';
  if (top.installments) return `${top.installments} taksit`;
  if (top.percent) return `%${top.percent.toLocaleString('tr-TR')}`;
  return tl(Math.max(top.amount ?? 0, c.benefit.max_total ?? 0));
}
