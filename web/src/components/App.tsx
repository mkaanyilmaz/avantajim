import { useEffect, useId, useMemo, useState, type ReactNode } from 'react';
import {
  AKBANK_LEVELS, ALLIANZ_LEVELS, campaigns, cards, EMPTY, formatDate, membershipsOf, places, tl, todayInIstanbul, type PlaceOption, type Saved,
} from '../lib/data';
import { findOffers, type Channel, type Offer } from '../lib/engine';
import { BestOffer, OfferRow } from './OfferView';
import PlacePicker from './PlacePicker';
import WalletPanel from './WalletPanel';

const STORAGE_KEY = 'avantajim.cuzdan.v1';
const NARROW = '(max-width: 859px)';
const CHANNELS: [Channel | null, string][] = [[null, 'Fark etmez'], ['store', 'Mağazada'], ['online', 'İnternette']];

function loadWallet(): Saved {
  try {
    const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null');
    if (!raw || !Array.isArray(raw.cards)) return EMPTY;
    const known = new Set(cards.map((c) => c.id));
    return {
      cards: raw.cards.filter((c: { id: string }) => known.has(c?.id)).map((c: { id: string; troy?: boolean }) => ({ id: c.id, troy: !!c.troy })),
      akbank: AKBANK_LEVELS.some((l) => l.id === raw.akbank) ? raw.akbank : 'none',
      allianz: ALLIANZ_LEVELS.some((l) => l.id === raw.allianz) ? raw.allianz : 'none',
      avansas: !!raw.avansas,
      mobildeniz: !!raw.mobildeniz,
      cepteteb: !!raw.cepteteb,
    };
  } catch {
    return EMPTY;
  }
}

/** "7.500", "7500" ve "7.500,50" yazımlarını okur. */
const parseAmount = (s: string) => Number(s.replace(/\./g, '').replace(',', '.')) || 0;

function Section({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return <section className="group"><h2>{title}</h2>{hint && <p className="hint">{hint}</p>}{children}</section>;
}

const Rows = ({ offers, render }: { offers: Offer[]; render: (o: Offer) => ReactNode }) => <ul className="rows">{offers.map(render)}</ul>;

export default function App() {
  const amountId = useId();
  const [wallet, setWallet] = useState<Saved>(EMPTY);
  const [loaded, setLoaded] = useState(false);
  const [walletOpen, setWalletOpen] = useState(true);
  const [place, setPlace] = useState<PlaceOption | null>(null);
  const [pickerKey, setPickerKey] = useState(0);
  const [amountText, setAmountText] = useState('');
  const [channel, setChannel] = useState<Channel | null>(null);

  useEffect(() => {
    const saved = loadWallet();
    setWallet(saved);
    // Telefonda kartlar kayıtlıysa panel kapalı başlar, arama öne çıkar.
    if (matchMedia(NARROW).matches && (saved.cards.length || membershipsOf(saved).length)) setWalletOpen(false);
    setLoaded(true);
  }, []);
  useEffect(() => {
    if (!loaded) return;
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(wallet)); } catch { /* gizli pencerede kayıt kapalı olabilir */ }
  }, [wallet, loaded]);

  const amount = parseAmount(amountText);
  const walletSize = wallet.cards.length + [wallet.akbank !== 'none', wallet.allianz !== 'none', wallet.avansas, wallet.mobildeniz].filter(Boolean).length;

  const results = useMemo(() => {
    if (!place) return null;
    const r = findOffers(campaigns, {
      place, amount, channel, today: todayInIstanbul(), wallet: { cards: wallet.cards, memberships: membershipsOf(wallet) },
    });
    // Tutar yazılmadan yalnızca tutardan bağımsız ayrıcalıklar gösterilebilir.
    return amount > 0 || r.perks.length ? r : null;
  }, [place, amount, channel, wallet]);

  // Telefonda açık kart listesi sonucu ekranın çok altına iter; ilk sonuçla birlikte kapanır.
  const hasResults = !!results && amount > 0;
  useEffect(() => {
    if (hasResults && matchMedia(NARROW).matches) setWalletOpen(false);
  }, [hasResults]);

  const [best, ...others] = results?.now ?? [];

  const tryExample = () => {
    setPlace(places.find((p) => p.key === 'boyner')!);
    setPickerKey((k) => k + 1);
    setAmountText('7.500');
  };

  return (
    <div className="layout">
      <form className="search" onSubmit={(e) => e.preventDefault()}>
        <h1>Hangi kartla ödemelisin?</h1>
        <div className="fields">
          <PlacePicker key={pickerKey} value={place} onChange={setPlace} />
          <div className="amount">
            <label htmlFor={amountId}>Tutar (TL)</label>
            <input
              id={amountId}
              inputMode="decimal"
              autoComplete="off"
              placeholder="7.500"
              value={amountText}
              onChange={(e) => setAmountText(e.target.value.replace(/[^\d.,]/g, '').slice(0, 12))}
              onBlur={() => amount > 0 && setAmountText(new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 2 }).format(amount))}
            />
          </div>
        </div>
        <fieldset className="channel">
          <legend>Nerede alacaksın?</legend>
          {CHANNELS.map(([v, label]) => (
            <label key={label}><input type="radio" name="channel" checked={channel === v} onChange={() => setChannel(v)} /><span>{label}</span></label>
          ))}
        </fieldset>
      </form>

      <aside className="wallet">
        <button type="button" className="wallet-head" aria-expanded={walletOpen} onClick={() => setWalletOpen((o) => !o)}>
          <span>Kartların ve üyeliklerin</span><b>{walletSize ? `${walletSize} seçili` : 'Seç'}</b>
        </button>
        {walletOpen && <WalletPanel key={String(loaded)} value={wallet} onChange={setWallet} />}
      </aside>

      <div className="results" aria-live="polite">
        {!results && (
          <div className="blank">
            <p>Kartlarını işaretle, mağazayı ve tutarı yaz. En çok kazandıran kampanya burada çıkar.</p>
            <button type="button" onClick={tryExample}>Örnek: Boyner'de 7.500 TL</button>
          </div>
        )}

        {results && best && (
          <>
            <Section title={`${place!.label} için en iyisi`}><BestOffer key={best.campaign.id} offer={best} amount={amount} /></Section>
            {others.length > 0 && (
              <Section title="Diğer seçenekler" hint="Kampanyaların birlikte kullanılıp kullanılamayacağını banka sayfasından kontrol et.">
                <Rows offers={others} render={(o) => <OfferRow key={o.campaign.id} offer={o} figure={tl(o.value)} />} />
              </Section>
            )}
          </>
        )}
        {results && !best && amount > 0 && (
          <div className="blank">
            <p>
              {walletSize
                ? `Seçtiğin kartlarla bu alışverişte hemen kazandıran bir kampanya yok.`
                : 'Henüz kart seçmedin. Kartlarını işaretlersen sana uyanları ayırabiliriz.'}
            </p>
          </div>
        )}

        {!!results?.later.length && (
          <Section title="Birden fazla alışverişle" hint="Bu alışveriş tek başına kazandırmaz, koşula sayılır.">
            <Rows offers={results.later} render={(o) => (
              <OfferRow key={o.campaign.id} offer={o} figure={tl(o.value)} caption={o.gap ? `Toplam harcaman ${tl(o.campaign.benefit.tiers[0].min_amount)} olunca` : undefined} />
            )} />
          </Section>
        )}
        {!!results?.perks.length && (
          <Section title="Ayrıcalıklar" hint="Kazancı tutara bağlı olmadığı için sıralamaya girmez.">
            <Rows offers={results.perks} render={(o) => <OfferRow key={o.campaign.id} offer={o} figure="Ayrıcalık" />} />
          </Section>
        )}
        {!!results?.nearMiss.length && (
          <Section title="Alt limite az kalanlar">
            <Rows offers={results.nearMiss} render={(o) => (
              <OfferRow key={o.campaign.id} offer={o} figure={`${tl(o.gap)} eksik`} caption={`Alt limit ${tl(o.campaign.benefit.tiers[0].min_amount)}`} />
            )} />
          </Section>
        )}
        {!!results?.installments.length && (
          <Section title="Taksit">
            <Rows offers={results.installments} render={(o) => (
              <OfferRow key={o.campaign.id} offer={o} figure={`${o.installments} taksit`} caption={`Ayda yaklaşık ${tl(Math.round(amount / o.installments))}`} />
            )} />
          </Section>
        )}
        {!!results?.notOwned.length && (
          <Section title="Sende olmayan kartlarla">
            <Rows offers={results.notOwned.slice(0, 5)} render={(o) => <OfferRow key={o.campaign.id} offer={o} figure={tl(o.value)} locked />} />
          </Section>
        )}
        {!!results?.expired.length && (
          <Section title="Süresi dolanlar">
            <ul className="expired">
              {results.expired.map((c) => <li key={c.id}>{c.title} <small>{formatDate(c.ends_on!)} tarihinde bitti</small></li>)}
            </ul>
          </Section>
        )}
      </div>
    </div>
  );
}
