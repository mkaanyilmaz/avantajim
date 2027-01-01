import { caption, headline } from '../lib/browse';
import { campaigns, membershipsOf, todayInIstanbul, type Saved } from '../lib/data';
import { isEligible, matchingCards } from '../lib/engine';
import { newYearPicks } from '../lib/newyear';
import { OfferRow } from './OfferView';

/** Arama yapılmadan önceki boş alanda, yeni yılla başlayan en kazançlı birkaç kampanya. Dönem dışında hiç görünmez. */
export default function NewYear({ wallet }: { wallet: Saved }) {
  const today = todayInIstanbul();
  const owned = { cards: wallet.cards, memberships: membershipsOf(wallet) };
  const picks = newYearPicks(campaigns, owned, today);
  if (!picks.length) return null;
  const mine = picks.some((c) => isEligible(c, owned));
  return (
    <section className="picks">
      <h2>Yeni yılda öne çıkanlar</h2>
      <p className="hint">Harcadığına göre en çok kazandıranlar{mine ? ', önce sende olan kartlar' : ''}.</p>
      <ul className="rows">
        {picks.map((c) => (
          <OfferRow
            key={c.id} figure={headline(c)} caption={caption(c)} today={today} locked={!isEligible(c, owned)} logo
            offer={{ campaign: c, value: 0, extraValue: 0, installments: 0, fee: 0, cardIds: matchingCards(c, owned.cards), viaCategory: false, gap: 0 }}
          />
        ))}
      </ul>
    </section>
  );
}
