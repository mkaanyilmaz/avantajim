import { campaigns, places, type PlaceOption } from './data';

/** Hiç seçim yapılmamışken gösterilen bilinen markalar. Kullanıldıkça kullanıcının kendi seçtikleri öne geçer. */
const POPULAR = [
  'trendyol', 'hepsiburada', 'boyner', 'migros', 'amazon', 'yemeksepeti', 'getir', 'ikea', 'starbucks', 'vatan', 'lc-waikiki', 'opet', 'mediamarkt', 'n11',
  'carrefoursa', 'a101', 'koctas', 'defacto', 'teknosa',
];
export const QUICK_COUNT = 8;
const STORAGE_KEY = 'avantajim.secilenler.v1';
type Counts = Record<string, number>;

const withCampaign = new Set(campaigns.flatMap((c) => c.scope.merchants));
const byId = new Map(places.filter((p) => p.merchantId && withCampaign.has(p.merchantId)).map((p) => [p.merchantId!, p]));
export const storeById = (id: string | null) => (id && byId.get(id)) || null;

export function quickStores(counts: Counts = {}): PlaceOption[] {
  const used = Object.keys(counts).sort((a, b) => counts[b] - counts[a]);
  return [...new Set([...used, ...POPULAR])].flatMap((id) => byId.get(id) ?? []).slice(0, QUICK_COUNT);
}

/** Hangi mağazaya kaç kez bakıldığı yalnızca bu tarayıcıda durur. */
export function loadCounts(): Counts {
  try {
    const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}');
    return Object.fromEntries(Object.entries(raw ?? {}).filter((e): e is [string, number] => typeof e[1] === 'number' && e[1] > 0));
  } catch {
    return {};
  }
}

export function countStore(id: string) {
  try {
    const counts = loadCounts();
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...counts, [id]: (counts[id] ?? 0) + 1 }));
  } catch { /* gizli pencerede kayıt kapalı olabilir */ }
}
