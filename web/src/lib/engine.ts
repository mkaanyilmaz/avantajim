export type BenefitKind =
  | 'discount' | 'statement_credit' | 'bonus' | 'chip_para' | 'points' | 'store_bonus' | 'installment'
  /** Tutarı hesaplanamayan ayrıcalık: ücretsiz üyelik, otopark, oranı uygulamada yazan kod */
  | 'perk';
export type PaymentMethod = 'garantipay' | 'bonusflas' | 'mobile_contactless_or_qr' | 'mobile_contactless' | 'juzdan_qr' | 'teb_qr' | 'chippin';
export type Channel = 'store' | 'online';

export interface Tier {
  min_amount: number;
  max_amount: number | null;
  amount?: number;
  percent?: number;
  installments?: number;
}

export interface Campaign {
  id: string;
  title: string;
  bank: string;
  benefit: {
    kind: BenefitKind;
    tiers: Tier[];
    max_total: number | null;
    max_uses: number | null;
    period: string;
    first_purchase_excluded: boolean;
    purchases_required: number;
    /** Alt limit tek alışverişle değil, dönem boyunca toplam harcamayla dolar */
    cumulative?: boolean;
    max_cart_amount: number | null;
    extra: { payment_method: PaymentMethod; amount: number; max_total: number | null } | null;
  };
  scope: { merchants: string[]; categories: string[]; all_merchants: boolean; channels: Channel[] };
  eligibility: { any_card: string[]; networks: string[]; any_membership: string[] };
  payment_method: PaymentMethod | null;
  participation: {
    required: boolean;
    channel: string | null;
    sms: [string, string] | null;
    code: string | null;
    paid_for: { amount: number; cards: string[] } | null;
  };
  starts_on: string | null;
  ends_on: string | null;
  /** Siteye ilk girdiği gün; bu bilgi tutulmaya başlamadan önce girenlerde yok */
  added_on?: string;
  sources: { id: string; url: string; seen_at: string }[];
  notes: string[];
  review: { status: 'ready' | 'needs_review'; issues: string[] };
}

export interface OwnedCard { id: string; troy: boolean }
export interface Wallet { cards: OwnedCard[]; memberships: string[] }

/** Alışveriş yapılacak yer: listedeki bir mağaza ya da yalnızca bir sektör. */
export interface Place { merchantId: string | null; category: string | null }

export interface Query {
  place: Place;
  amount: number;
  channel: Channel | null;
  wallet: Wallet;
  /** YYYY-AA-GG, İstanbul saati */
  today: string;
}

export interface Offer {
  campaign: Campaign;
  /** Bu alışverişte (ya da koşul tamamlanınca) kazanılan, katılım ücreti düşülmüş tutar */
  value: number;
  /** Belirtilen ödeme yöntemi seçilirse eklenen tutar */
  extraValue: number;
  installments: number;
  fee: number;
  /** Kampanyaya uyan, kullanıcının sahip olduğu kartlar */
  cardIds: string[];
  /** Mağaza adıyla değil sektörle eşleşti: iş yerinin sektör kaydına bağlı */
  viaCategory: boolean;
  /** Alt limite kalan tutar */
  gap: number;
}

export interface Results {
  now: Offer[];
  later: Offer[];
  installments: Offer[];
  nearMiss: Offer[];
  notOwned: Offer[];
  perks: Offer[];
  expired: Campaign[];
}

const KIND_ORDER: BenefitKind[] = ['discount', 'statement_credit', 'bonus', 'chip_para', 'points', 'store_bonus', 'installment', 'perk'];
const round = (n: number) => Math.round(n * 100) / 100;

export function matchPlace(c: Campaign, place: Place, channel: Channel | null): 'direct' | 'category' | null {
  if (channel && !c.scope.channels.includes(channel)) return null;
  if (c.scope.all_merchants) return 'direct';
  if (place.merchantId && c.scope.merchants.includes(place.merchantId)) return 'direct';
  if (place.category && c.scope.categories.includes(place.category)) return place.merchantId ? 'category' : 'direct';
  return null;
}

export function matchingCards(c: Campaign, cards: OwnedCard[]): string[] {
  const { any_card, networks } = c.eligibility;
  return cards
    .filter((k) => !any_card.length || any_card.includes(k.id))
    .filter((k) => !networks.includes('troy') || k.troy)
    .filter((k) => !(networks.includes('mastercard') || networks.includes('visa')) || !k.troy)
    .map((k) => k.id);
}

export function isEligible(c: Campaign, wallet: Wallet): boolean {
  const { any_card, networks, any_membership } = c.eligibility;
  if ((any_card.length || networks.length) && !matchingCards(c, wallet.cards).length) return false;
  return !any_membership.length || any_membership.some((m) => wallet.memberships.includes(m));
}

function tierFor(c: Campaign, amount: number): Tier | undefined {
  // Kademeler artan sırada; kuruş boşluklarında (19.999 – 20.000 arası) alttaki kademe geçerli sayılır.
  return [...c.benefit.tiers].reverse().find((t) => amount >= t.min_amount);
}

export function rewardFor(c: Campaign, amount: number): number {
  const tier = tierFor(c, amount);
  if (!tier || c.benefit.kind === 'installment') return 0;
  const reward = tier.amount ?? (amount * (tier.percent ?? 0)) / 100;
  return round(Math.min(reward, c.benefit.max_total ?? Infinity, amount));
}

function toOffer(c: Campaign, q: Query, viaCategory: boolean, owned: boolean): Offer {
  const cardIds = matchingCards(c, q.wallet.cards);
  const gap = round(Math.max(0, c.benefit.tiers[0].min_amount - q.amount));
  // Toplam harcama koşulunda bu alışveriş yetmese de hedefe sayılır.
  const reward = c.benefit.cumulative && gap ? c.benefit.tiers[0].amount ?? 0 : rewardFor(c, q.amount);
  const { extra, max_total } = c.benefit;
  const paid = c.participation.paid_for;
  // Ücretsiz katılan bir kartı varsa ücret sayılmaz.
  const fee = owned && paid && cardIds.length && cardIds.every((id) => paid.cards.includes(id)) ? paid.amount : 0;
  return {
    campaign: c,
    value: round(reward - fee),
    extraValue: extra && reward ? round(Math.min(extra.amount, (max_total ?? Infinity) - reward)) : 0,
    installments: tierFor(c, q.amount)?.installments ?? 0,
    fee,
    cardIds,
    viaCategory,
    gap,
  };
}

const byValue = (a: Offer, b: Offer) =>
  b.value - a.value ||
  KIND_ORDER.indexOf(a.campaign.benefit.kind) - KIND_ORDER.indexOf(b.campaign.benefit.kind) ||
  a.campaign.title.localeCompare(b.campaign.title, 'tr');

export function findOffers(campaigns: Campaign[], q: Query): Results {
  const r: Results = { now: [], later: [], installments: [], nearMiss: [], notOwned: [], perks: [], expired: [] };

  for (const c of campaigns) {
    const match = matchPlace(c, q.place, q.channel);
    if (!match) continue;
    if (c.starts_on && c.starts_on > q.today) continue;
    if (c.benefit.max_cart_amount && q.amount > c.benefit.max_cart_amount) continue;
    if (c.ends_on && c.ends_on < q.today) { r.expired.push(c); continue; }

    const owned = isEligible(c, q.wallet);
    const offer = toOffer(c, q, match === 'category', owned);
    const isInstallment = c.benefit.kind === 'installment';

    // Mağazaya bağlı olmayan ayrıcalık her aramada yinelenmesin; tüm kampanyalar sayfasında durur.
    if (c.benefit.kind === 'perk') { if (owned && !c.scope.all_merchants) r.perks.push(offer); continue; }
    if (!(q.amount > 0)) continue;

    if (offer.gap > 0 && c.benefit.cumulative) {
      if (owned) r.later.push(offer);
    } else if (offer.gap > 0) {
      if (owned && !isInstallment && offer.gap <= q.amount / 2) r.nearMiss.push(offer);
    } else if (!owned) {
      // Her yerde geçen kart özelliği (Encard Genç, GetirFinans %1, Paycell Sticker %20) sende yoksa her aramada önerilmesin.
      const cardFeature = c.scope.all_merchants && (c.benefit.period === 'month' || (c.benefit.tiers[0].percent !== undefined && !c.benefit.tiers[0].min_amount));
      if (!isInstallment && !cardFeature) r.notOwned.push(offer);
    } else if (isInstallment) r.installments.push(offer);
    else if (offer.value <= 0) continue;
    else if (c.benefit.first_purchase_excluded || c.benefit.purchases_required > 1) r.later.push(offer);
    else r.now.push(offer);
  }

  r.now.sort(byValue);
  r.later.sort(byValue);
  r.notOwned.sort(byValue);
  r.installments.sort((a, b) => b.installments - a.installments);
  r.nearMiss.sort((a, b) => a.gap - b.gap);
  return r;
}
