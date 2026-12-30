import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from 'react';
import { flushSync } from 'react-dom';
import {
  campaigns, EMPTY, formatDate, membershipsOf, places, tl, todayInIstanbul, type PlaceOption, type Saved,
} from '../lib/data';
import { findOffers, type Channel, type Offer } from '../lib/engine';
import { countStore } from '../lib/quick';
import { loadWallet, saveWallet } from '../lib/wallet';
import { BestOffer, OfferRow } from './OfferView';
import PlacePicker from './PlacePicker';
import QuickStores from './QuickStores';
import WalletPanel from './WalletPanel';

const NARROW = '(max-width: 859px)';
const CHANNELS: [Channel | null, string][] = [[null, 'Fark etmez'], ['store', 'Mağazada'], ['online', 'İnternette']];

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
  // null: henüz bilinmiyor. Dar ekranda kapalı, geniş ekranda açık görünür (global.css).
  const [walletOpen, setWalletOpen] = useState<boolean | null>(null);
  const walletRef = useRef<HTMLElement>(null);
  const amountRef = useRef<HTMLInputElement>(null);
  const [place, setPlace] = useState<PlaceOption | null>(null);
  const [pickerKey, setPickerKey] = useState(0);
  const [amountText, setAmountText] = useState('');
  const [channel, setChannel] = useState<Channel | null>(null);

  useEffect(() => {
    const saved = loadWallet();
    setWallet(saved);
    // Telefonda uzun kart listesi kapalı başlar, arama ve hızlı markalar öne çıkar.
    setWalletOpen(!matchMedia(NARROW).matches);
    setLoaded(true);
  }, []);
  useEffect(() => {
    if (!loaded) return;
    saveWallet(wallet);
  }, [wallet, loaded]);

  const amount = parseAmount(amountText);
  const walletSize = wallet.cards.length + [wallet.akbank !== 'none', wallet.allianz !== 'none', wallet.avansas, wallet.mobildeniz, wallet.cepteteb, wallet.trendyolPlus, wallet.hepsiburadaPremium].filter(Boolean).length;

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

  // Telefonda mağaza seçilince sıra tutarda.
  useEffect(() => {
    if (place && !amountText && matchMedia(NARROW).matches) amountRef.current?.focus();
  }, [place]);
  const closeWallet = () => {
    // Önce liste ekrandan kalkmalı, yoksa kaydırma sonucun ortasında biter.
    flushSync(() => setWalletOpen(false));
    if (walletRef.current!.getBoundingClientRect().top < 0) walletRef.current!.scrollIntoView({ block: 'start' });
  };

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
          <PlacePicker key={pickerKey} value={place} onChange={(p) => { setPlace(p); if (p?.merchantId) countStore(p.merchantId); }} />
          <div className="amount">
            <label htmlFor={amountId}>Tutar (TL)</label>
            <input
              id={amountId}
              ref={amountRef}
              enterKeyHint="done"
              onKeyDown={(e) => { if (e.key === 'Enter') e.currentTarget.blur(); }}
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

      <aside className="wallet" ref={walletRef}>
        <button type="button" className="wallet-head" aria-expanded={walletOpen ?? true} onClick={() => (walletOpen ? closeWallet() : setWalletOpen(true))}>
          <span>Kartların ve üyeliklerin</span><b>{walletSize ? `${walletSize} seçili` : 'Seç'}</b>
        </button>
        {walletOpen !== false && (
          <div className={walletOpen === null ? 'wallet-wait' : undefined}>
            <WalletPanel key={String(loaded)} value={wallet} onChange={setWallet} />
            <button type="button" className="wallet-done" onClick={closeWallet}>Tamam</button>
          </div>
        )}
      </aside>

      <div className="results" aria-live="polite">
        {!results && (
          <div className="blank">
            <p>Kartlarını işaretle, mağazayı ve tutarı yaz. En çok kazandıran kampanya burada çıkar.</p>
            <button type="button" onClick={tryExample}>Örnek: Boyner'de 7.500 TL</button>
            <QuickStores label="Ya da bir markanın bütün kampanyalarına bak" />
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
