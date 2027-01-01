import { categoriesOf } from './browse';
import { isEligible, rewardFor, type Campaign, type Wallet } from './engine';

/** Tema ve öne çıkanlar her yıl 15 Aralık ile 15 Ocak arasında kendiliğinden açılır. Page.astro'daki kısa betik aynı aralığı kullanır. */
export function season(today: string): { from: string; to: string } | null {
  const day = today.slice(5);
  const year = Number(today.slice(0, 4));
  if (day >= '12-15') return { from: `${year}-12-15`, to: `${year + 1}-01-15` };
  return day <= '01-15' ? { from: `${year - 1}-12-15`, to: `${year}-01-15` } : null;
}

export const PICKS = 5;
const MAX_SPEND = 10_000;
const MIN_GAIN = 250;
const PER_BANK = 2;
/** Az kişiye uyan sektörler */
const NICHE = ['yurt-disi', 'elektrikli-sarj'];

/** Kampanyanın en iyi kullanımı: kaç TL harcayınca kaç TL kazandırır. */
function bestUse(c: Campaign): { spend: number; gain: number } {
  const uses = c.benefit.tiers.map((t) => {
    const full = t.percent && c.benefit.max_total ? (c.benefit.max_total * 100) / t.percent : 0;
    const spend = Math.max(t.min_amount, full);
    return { spend, gain: rewardFor(c, spend) };
  }).filter((u) => u.spend > 0 && u.spend <= MAX_SPEND && u.gain >= MIN_GAIN);
  return uses.sort((a, b) => b.gain / b.spend - a.gain / a.spend)[0] ?? { spend: 0, gain: 0 };
}

/** Koşulsuz sayılabilecekler: tek alışverişte kazandıran, her yerde harcanabilen, yaşa ya da doğrulamaya bağlı olmayan. */
const simple = (c: Campaign) =>
  !['installment', 'perk', 'store_bonus'].includes(c.benefit.kind) && !c.benefit.cumulative && !c.benefit.first_purchase_excluded
  && c.benefit.purchases_required === 1 && !categoriesOf(c).some((k) => NICHE.includes(k)) && c.review.status === 'ready' && !c.notes.some((n) => /\d yaş/.test(n));

/** Yeni yılla başlayanların içinden harcadığına göre en çok kazandıranlar; sende olan kartlara uyanlar önce. */
export function newYearPicks(campaigns: Campaign[], wallet: Wallet, today: string): Campaign[] {
  const s = season(today);
  if (!s) return [];
  const ranked = campaigns
    .filter((c) => c.starts_on && c.starts_on >= s.from && c.starts_on <= today && (!c.ends_on || c.ends_on >= today) && simple(c))
    .map((c) => ({ c, mine: isEligible(c, wallet), ...bestUse(c) }))
    .filter((x) => x.gain > 0)
    .sort((a, b) => Number(b.mine) - Number(a.mine) || b.gain / b.spend - a.gain / a.spend || b.gain - a.gain
      || b.c.eligibility.any_card.length - a.c.eligibility.any_card.length || a.c.id.localeCompare(b.c.id));
  // Aynı mağaza ya da sektör iki kez çıkmasın; sende olmayan kartlarda liste tek bankayla dolmasın.
  const places = new Set<string>();
  const banks = new Map<string, number>();
  const picks: Campaign[] = [];
  for (const { c, mine } of ranked) {
    const where = [...c.scope.merchants, ...c.scope.categories];
    const used = banks.get(c.bank) ?? 0;
    if (picks.length === PICKS) break;
    if (where.some((w) => places.has(w)) || (!mine && used >= PER_BANK)) continue;
    where.forEach((w) => places.add(w));
    banks.set(c.bank, used + 1);
    picks.push(c);
  }
  return picks;
}
