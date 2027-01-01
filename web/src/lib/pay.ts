import { cardName, membershipName, METHOD_LABEL } from './data';
import type { Campaign, Offer } from './engine';

const POINTS: Record<string, string> = {
  Halkbank: 'ParafPara', 'Kuveyt Türk': 'Altın Puan', 'Yapı Kredi': 'Worldpuan', GetirFinans: 'GetirPara', 'İş Bankası': 'MaxiPuan', 'Ziraat Bankası': 'Jest Lira', QNB: 'ParaPuan', Hopi: 'Paracık', Chippin: 'ChipPuan', 'Hepsiburada Premium': 'Hepsipara',
};

/** Kazancın adı: "ParafPara", "anında indirim" */
export function rewardName(c: Campaign): string {
  switch (c.benefit.kind) {
    case 'discount': return 'anında indirim';
    case 'statement_credit': return 'sonradan indirim';
    case 'bonus': return 'bonus';
    case 'chip_para': return 'chip-para';
    case 'points': return POINTS[c.bank] ?? 'puan';
    case 'store_bonus': return 'mağaza puanı';
    case 'installment': return 'taksit';
    default: return 'ayrıcalık';
  }
}

/** Kampanya bir kart istiyor mu? Yalnızca üyelik isteyen kampanyada her kartla ödenebilir. */
export const needsCard = ({ eligibility: e }: Campaign) => e.any_card.length + e.networks.length > 0;

/** Kazandıran kart ya da üyelik: sende olan kartlar, sende yoksa geçerli olanlardan ilki. */
export function payWith(o: Offer): string {
  const { any_card, networks, any_membership: members } = o.campaign.eligibility;
  if (needsCard(o.campaign)) {
    const own = o.cardIds.map(cardName);
    if (own.length) return own.length > 2 ? `${own.slice(0, -1).join(', ')} veya ${own.at(-1)}` : own.join(' veya ');
    if (any_card.length) return cardName(any_card[0]) + (any_card.length > 1 ? ` ve ${any_card.length - 1} kart daha` : '');
    return `${networks.map((n) => (n === 'troy' ? 'TROY' : n[0].toUpperCase() + n.slice(1))).join(' veya ')} logolu kart`;
  }
  return members.length === 1 ? membershipName(members[0]).replace(/ (üyesi|müşterisi)$/, '') : o.campaign.bank;
}

/** Kampanyanın geçtiği yer; aranan mağazanın kendi adıysa yinelenmez. */
export function scopeName(c: Campaign, store?: string): string | null {
  const at = c.title.indexOf(':');
  const name = at > 0 ? c.title.slice(0, at) : null;
  return name && name !== store ? name : null;
}

const INSTALLMENT_ONLY = 'Yalnızca taksitli ödemede geçerli.';
export const isLimit = (note: string) => /^Yalnızca\b/.test(note);
export const otherNotes = (c: Campaign) => c.notes.filter((n) => !isLimit(n));

/** Ödeme adımı ve ödülü kaçırtacak koşullar */
export function paySteps(o: Offer): string[] {
  const { payment_method: method, notes } = o.campaign;
  const how = [method && `${METHOD_LABEL[method]} ile`, notes.includes(INSTALLMENT_ONLY) && 'taksitli'].filter(Boolean).join(', ');
  const pay = needsCard(o.campaign) && o.cardIds.length ? `${payWith(o)} ${/kart\S*$/i.test(payWith(o)) ? 'ile' : 'kartınla'} ${how ? `${how} ` : ''}öde.` : how ? `Ödemeyi ${how} yap.` : null;
  return [...(pay ? [pay] : []), ...notes.filter((n) => isLimit(n) && n !== INSTALLMENT_ONLY)];
}

/** Mesajlar uygulamasını metin ve numara dolu açar; gönderen kullanıcıdır. "?&" hem iPhone'da hem Android'de çalışır. */
export const smsLink = ([text, number]: [string, string] | string[]) => `sms:${number}?&body=${encodeURIComponent(text)}`;

/** Kopyalanabilecek gerçek kod; "Akbank Mobil'den alınır" gibi açıklamalar değil. */
export const copyable = (code: string | null) => (code && /^[A-Za-z0-9]+$/.test(code) && /\d|^[A-Z]+$/.test(code) ? code : null);
