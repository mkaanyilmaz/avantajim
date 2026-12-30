import { cardName, formatDate, KIND_LABEL, membershipName, METHOD_LABEL, tl } from '../lib/data';
import type { Offer } from '../lib/engine';
import { CampaignLogo } from './Logo';

/** Kullanıcının ödemeden önce ve öderken yapması gerekenler */
function steps(o: Offer): string[] {
  const { participation: p, payment_method: method, benefit: b } = o.campaign;
  const list: string[] = [];
  const sms = p.sms && `${p.sms[0]} yazıp ${p.sms[1]} numarasına SMS gönder`;
  const byApp = p.channel && p.channel !== 'SMS' ? p.channel : null;
  if (byApp || sms) list.push(`Ödemeden önce kampanyaya katıl: ${[byApp, sms].filter(Boolean).join(' ya da ')}.`);
  if (p.code) list.push(/^[A-Z0-9]+$/.test(p.code) ? `İndirim kodu: ${p.code}` : `İndirim kodu: ${p.code}.`);
  // Yalnızca üyelik isteyen kampanyada kart şartı yoktur.
  const { any_card, networks } = o.campaign.eligibility;
  if (o.cardIds.length && (any_card.length || networks.length)) list.push(`Şu kartla öde: ${o.cardIds.map(cardName).join(' veya ')}.`);
  if (o.campaign.eligibility.networks.includes('mastercard')) list.push('Kartın Mastercard logolu olmalı.');
  if (o.campaign.eligibility.networks.includes('visa')) list.push('Kartın Visa logolu olmalı.');
  if (method) list.push(`Ödemeyi ${METHOD_LABEL[method]} ile yap.`);
  if (b.first_purchase_excluded) list.push('İlk uygun alışveriş ödül kazandırmaz, sonrakiler kazandırır.');
  if (b.cumulative) list.push(`Kampanya boyunca toplam ${tl(b.tiers[0].min_amount)} harcama gerekir.`);
  if (b.purchases_required > 1) list.push(`Ayrı günlerde ${b.purchases_required} uygun alışveriş gerekir.`);
  if (o.fee) list.push(`Bu kart için ${tl(o.fee)} katılım ücreti var, tutardan düşüldü.`);
  return list;
}

function eligibleNames(o: Offer): string {
  const { any_card, networks, any_membership } = o.campaign.eligibility;
  const logo = networks.includes('troy') ? ' (TROY logolu)' : networks.includes('mastercard') ? ' (Mastercard logolu)' : networks.includes('visa') ? ' (Visa logolu)' : '';
  if (any_card.length) {
    const more = any_card.length > 5 ? ` ve ${any_card.length - 4} kart daha` : '';
    return any_card.slice(0, more ? 4 : 5).map(cardName).join(', ') + more + logo;
  }
  if (networks.length) return `Bankası fark etmeyen kart${logo}`;
  return any_membership.map(membershipName).join(' veya ');
}

export function Details({ offer: o, locked = false }: { offer: Offer; locked?: boolean }) {
  const { campaign: c } = o;
  return (
    <div className="details">
      {locked ? <p>Geçerli olduğu yer: {eligibleNames(o)}.</p> : (
        <ul>{steps(o).map((s) => <li key={s}>{s}</li>)}</ul>
      )}
      {o.viaCategory && <p>Sektör kampanyası: mağazanın bankada bu sektörde kayıtlı olması gerekir.</p>}
      {c.notes.map((n) => <p key={n}>{n}</p>)}
      {c.review.issues.map((n) => <p key={n} className="warn">Doğrulanmalı: {n}</p>)}
      <p className="source">
        {c.ends_on ? `Son gün ${formatDate(c.ends_on)}. ` : ''}
        <a href={c.sources[0].url} target="_blank" rel="noopener noreferrer">{c.bank} sayfasında koşulları gör</a>
      </p>
    </div>
  );
}

const extraText = (o: Offer) => {
  const extra = o.campaign.benefit.extra;
  return extra && o.extraValue > 0 ? `${METHOD_LABEL[extra.payment_method]} ile +${tl(o.extraValue)}` : null;
};

export function BestOffer({ offer: o, amount }: { offer: Offer; amount: number }) {
  const instant = o.campaign.benefit.kind === 'discount';
  return (
    <article className="tag">
      <div className="tag-main">
        <p className="tag-kind">{KIND_LABEL[o.campaign.benefit.kind]}</p>
        <p className="tag-value">{tl(o.value)}</p>
        {extraText(o) && <p className="tag-extra">{extraText(o)}</p>}
      </div>
      <div className="tag-side">
        <h3>{o.campaign.title}</h3>
        <p className="tag-sum">
          {instant
            ? <>Kasada <b>{tl(amount - o.value)}</b> ödersin.</>
            : <>Kasada <b>{tl(amount)}</b> ödersin, kazancın sonra yüklenir.</>}
        </p>
        <Details offer={o} />
      </div>
    </article>
  );
}

interface RowProps { offer: Offer; figure: string; caption?: string; locked?: boolean; logo?: boolean }
/** logo: farklı mağazaların yan yana durduğu listede; tek mağazanın sonuçlarında aynı logo yinelenmesin. */
export function OfferRow({ offer: o, figure, caption, locked, logo }: RowProps) {
  return (
    <li>
      <details className={logo ? 'row with-logo' : 'row'}>
        <summary>
          <span className="row-figure">{figure}</span>
          {logo && <CampaignLogo campaign={o.campaign} />}
          <span className="row-text">
            <strong>{o.campaign.title}</strong>
            <small>
              {[caption ?? KIND_LABEL[o.campaign.benefit.kind], o.campaign.bank, extraText(o)].filter(Boolean).join(', ')}
              {o.campaign.review.status === 'needs_review' && <em> Doğrulanmalı</em>}
            </small>
          </span>
        </summary>
        <Details offer={o} locked={locked} />
      </details>
    </li>
  );
}
