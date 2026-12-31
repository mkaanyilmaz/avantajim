import { useState } from 'react';
import { cardName, endDate, endsText, formatDate, KIND_LABEL, membershipName, METHOD_LABEL, tl, todayInIstanbul } from '../lib/data';
import type { Offer } from '../lib/engine';
import { copyable, needsCard, otherNotes, paySteps, payWith, rewardName, scopeName, smsLink } from '../lib/pay';
import { CampaignLogo } from './Logo';

/** Kullanıcının ödemeden önce ve öderken yapması gerekenler, sırasıyla */
function steps(o: Offer): string[] {
  const { participation: p, benefit: b } = o.campaign;
  const list: string[] = [];
  const sms = p.sms && `${p.sms[0]} yazıp ${p.sms[1]} numarasına SMS gönder`;
  const byApp = p.channel && p.channel !== 'SMS' ? p.channel : null;
  if (byApp || sms) list.push(`Ödemeden önce kampanyaya katıl: ${[byApp, sms].filter(Boolean).join(' ya da ')}.`);
  if (p.code) list.push(`İndirim kodu: ${p.code}${copyable(p.code) ? '' : '.'}`);
  list.push(...paySteps(o));
  if (o.campaign.eligibility.networks.includes('mastercard')) list.push('Kartın Mastercard logolu olmalı.');
  if (o.campaign.eligibility.networks.includes('visa')) list.push('Kartın Visa logolu olmalı.');
  if (b.first_purchase_excluded) list.push('İlk uygun alışveriş ödül kazandırmaz, sonrakiler kazandırır.');
  if (b.cumulative) list.push(`Kampanya boyunca toplam ${tl(b.tiers[0].min_amount)} harcama gerekir.`);
  if (b.purchases_required > 1) list.push(b.period === 'month' ? `Ay içinde en az ${b.purchases_required} alışveriş gerekir.` : `Ayrı günlerde ${b.purchases_required} uygun alışveriş gerekir.`);
  if (o.fee) list.push(`Bu kart için ${tl(o.fee)} katılım ücreti var, tutardan düşüldü.`);
  return list;
}

/** SMS'i ve kodu elle yazdırmayan düğmeler */
function Actions({ offer: o }: { offer: Offer }) {
  const { sms, code } = o.campaign.participation;
  const text = copyable(code);
  const [copied, setCopied] = useState<boolean | null>(null);
  if (!sms && !text) return null;
  const copy = () => navigator.clipboard.writeText(text!).then(() => setCopied(true), () => setCopied(false));
  return (
    <div className="actions">
      {sms && <a href={smsLink(sms)}>SMS'i hazırla: {sms[0]}, {sms[1]}</a>}
      {text && <button type="button" onClick={copy}>{copied ? 'Kopyalandı' : 'Kodu kopyala'}: {text}</button>}
      <span className="sr-only" aria-live="polite">{copied ? 'Kod kopyalandı' : ''}</span>
      {copied === false && <p>Kopyalanamadı, kodu elle yaz.</p>}
    </div>
  );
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

export function Details({ offer: o, locked = false, titled = false, today = todayInIstanbul() }: { offer: Offer; locked?: boolean; titled?: boolean; today?: string }) {
  const { campaign: c } = o;
  return (
    <div className="details">
      {titled && <p className="name">{c.title}</p>}
      {locked ? <p>Geçerli olduğu yer: {eligibleNames(o)}.</p> : (
        <><ol>{steps(o).map((s) => <li key={s}>{s}</li>)}</ol><Actions offer={o} /></>
      )}
      {o.viaCategory && <p>Sektör kampanyası: mağazanın bankada bu sektörde kayıtlı olması gerekir.</p>}
      {(locked ? c.notes : otherNotes(c)).map((n) => <p key={n}>{n}</p>)}
      {c.review.issues.map((n) => <p key={n} className="warn">Doğrulanmalı: {n}</p>)}
      <p className="source">
        {c.ends_on && (!endsText(c.ends_on, today).startsWith('son gün')
          ? <><b>{sentence(endsText(c.ends_on, today))}</b> ({formatDate(c.ends_on)}). </>
          : `Son gün ${endDate(c.ends_on, today)}. `)}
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
        <h3 className="tag-pay">{payWith(o)} ile{needsCard(o.campaign) ? ' öde' : ''}</h3>
        <p className="tag-gain"><span>{tl(o.value)}</span> {rewardName(o.campaign)}{instant ? '' : ' kazan'}</p>
        {extraText(o) && <p className="tag-extra">{extraText(o)}</p>}
      </div>
      <div className="tag-side">
        <Details offer={o} />
        <p className="tag-sum">
          {o.campaign.title}.{' '}
          {instant
            ? <>Kasada <b>{tl(amount - o.value)}</b> ödersin.</>
            : <>Kasada <b>{tl(amount)}</b> ödersin, kazancın sonra yüklenir.</>}
        </p>
      </div>
    </article>
  );
}

const sentence = (t: string) => t.charAt(0).toLocaleUpperCase('tr') + t.slice(1);

interface RowProps {
  offer: Offer;
  figure: string;
  caption?: string;
  locked?: boolean;
  /** Farklı mağazaların yan yana durduğu listede; tek mağazanın sonuçlarında aynı logo yinelenmesin. */
  logo?: boolean | 'giver';
  /** Aranan mağaza: satırın başında kampanyanın adı yerine kart durur, mağaza adı yinelenmez. */
  store?: string;
  /** Verilirse satırda bitişe kalan süre de yazar; bir iki gün kaldıysa koyu. */
  today?: string;
  /** Başlığın yanında küçük "Yeni" yazar. */
  fresh?: boolean;
}
export function OfferRow({ offer: o, figure, caption, locked, logo, store, today, fresh }: RowProps) {
  const c = o.campaign;
  const ends = today && c.ends_on ? endsText(c.ends_on, today) : null;
  const byCard = store !== undefined;
  const who = payWith(o);
  const about = byCard
    ? [scopeName(c, store), caption ?? rewardName(c), c.bank !== who && c.bank, extraText(o)]
    : [caption ?? KIND_LABEL[c.benefit.kind], c.bank, extraText(o)];
  return (
    <li>
      <details className={logo ? 'row with-logo' : 'row'}>
        <summary>
          <span className="row-figure">{figure}</span>
          {logo && <CampaignLogo campaign={c} giver={logo === 'giver'} />}
          <span className="row-text">
            <strong>{byCard ? who : c.title}{fresh && <> <i className="new">Yeni</i></>}</strong>
            <small>
              {sentence(about.filter(Boolean).join(', '))}
              {ends && <>, {/bitiyor$/.test(ends) ? <b>{ends}</b> : ends}</>}
              {c.review.status === 'needs_review' && <em> Doğrulanmalı</em>}
            </small>
          </span>
        </summary>
        <Details offer={o} locked={locked} titled={byCard} today={today} />
      </details>
    </li>
  );
}
