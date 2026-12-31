import { useEffect, useMemo, useRef, useState } from 'react';
import { browse, categoriesOf, EVERYWHERE, groupOf, GROUPS, headline, isOwn, type Filter, type Group, type Picked } from '../lib/browse';
import { campaigns, CATEGORY_NAMES, EMPTY, isNew, KIND_LABEL, membershipsOf, tl, todayInIstanbul, updated, type PlaceOption, type Saved } from '../lib/data';
import { isEligible, matchingCards, type Campaign, type Offer } from '../lib/engine';
import { storeById } from '../lib/quick';
import { loadWallet } from '../lib/wallet';
import { OfferRow } from './OfferView';
import QuickStores from './QuickStores';

interface Option { id: string; name: string }

const PAGE = 50;
const GROUP_TITLE: Record<Group, string> = {
  store: 'Mağazanın kendi kampanyaları', named: 'Bu mağazada geçen kart ve üyelik kampanyaları', general: 'Sektör kampanyaları ve her yerde geçenler',
};
const BUILT_ON = Object.values(updated).sort().at(-1)!;
const byName = (a: Option, b: Option) => a.name.localeCompare(b.name, 'tr');
const BANKS: Option[] = [...new Set(campaigns.map((c) => c.bank))].map((b) => ({ id: b, name: b })).sort(byName);
const CATEGORIES: Option[] = [...new Set(campaigns.flatMap(categoriesOf))]
  .map((id) => ({ id, name: id === EVERYWHERE ? 'Tüm alışverişler' : CATEGORY_NAMES[id] ?? id })).sort(byName);
const KINDS: Option[] = [{ id: 'para', name: 'İndirim, bonus, puan' }, { id: 'taksit', name: 'Taksit' }, { id: 'ayricalik', name: 'Ayrıcalık' }];
const NO_FILTER: Filter = { text: '', banks: null, categories: null, kinds: null };

const caption = (c: Campaign) => {
  const from = c.benefit.tiers[0].min_amount;
  return [KIND_LABEL[c.benefit.kind], from > 1 && `${tl(from)} ve üzeri`].filter(Boolean).join(', ');
};

function Picker({ label, options, value, onChange }: { label: string; options: Option[]; value: Picked; onChange: (v: Picked) => void }) {
  const isOn = (id: string) => !value || value.includes(id);
  const toggle = (id: string) => {
    const next = options.map((o) => o.id).filter((x) => (x === id ? !isOn(x) : isOn(x)));
    onChange(next.length === options.length ? null : next);
  };
  const summary = !value ? 'Hepsi' : !value.length ? 'Hiçbiri' : value.length === 1 ? options.find((o) => o.id === value[0])!.name : `${value.length} seçili`;
  return (
    <details className="pick">
      <summary><span>{label}</span><b>{summary}</b></summary>
      <div className="pick-all">
        <button type="button" disabled={!value} onClick={() => onChange(null)}>Tümünü seç</button>
        <button type="button" disabled={value?.length === 0} onClick={() => onChange([])}>Hepsini kaldır</button>
      </div>
      <ul>
        {options.map((o) => (
          <li key={o.id}><label><input type="checkbox" checked={isOn(o.id)} onChange={() => toggle(o.id)} /><span>{o.name}</span></label></li>
        ))}
      </ul>
    </details>
  );
}

export default function AllCampaigns() {
  const [wallet, setWallet] = useState<Saved>(EMPTY);
  const [filter, setFilter] = useState<Filter>(NO_FILTER);
  const [store, setStore] = useState<PlaceOption | null>(null);
  const [mine, setMine] = useState(false);
  const [shown, setShown] = useState(PAGE);
  const [more, setMore] = useState(false);
  // Sayfa önceden hazırlanır; ilk çizim aynı günü kullanmalı, gerçek gün yüklenince gelir.
  const [today, setToday] = useState(BUILT_ON);
  const form = useRef<HTMLFormElement>(null);
  const count = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    const refresh = () => setToday(todayInIstanbul());
    refresh();
    document.addEventListener('visibilitychange', refresh);
    return () => document.removeEventListener('visibilitychange', refresh);
  }, []);
  useEffect(() => {
    const saved = loadWallet();
    const asked = storeById(new URLSearchParams(location.search).get('magaza'));
    setWallet(saved);
    setStore(asked);
    // Bir markanın "bütün kampanyaları" istenerek gelindiyse süzülmez.
    setMine(!asked && saved.cards.length + membershipsOf(saved).length > 0);
  }, []);
  const pickStore = (s: PlaceOption | null) => {
    setStore(s);
    setShown(PAGE);
    // Yenileyince ya da bağlantı paylaşılınca seçim kaybolmasın.
    history.replaceState(null, '', s ? `?magaza=${s.merchantId}` : location.pathname);
  };

  const owned = useMemo(() => ({ cards: wallet.cards, memberships: membershipsOf(wallet) }), [wallet]);
  const hasWallet = owned.cards.length + owned.memberships.length > 0;
  const list = useMemo(
    () => browse(campaigns, { ...filter, store }, today).filter((c) => !mine || isEligible(c, owned)),
    [filter, store, mine, owned, today],
  );
  // Listenin ortasındayken seçim değişirse yeni listenin başına dönülür; yoksa sonuçlar üstteki çubuğun arkasında kalır.
  useEffect(() => {
    const bar = form.current!.getBoundingClientRect().bottom;
    const top = count.current!.getBoundingClientRect().top;
    if (top < bar) scrollBy(0, top - bar - 12);
  }, [filter, store, mine]);
  const change = (next: Partial<Filter>) => { setFilter({ ...filter, ...next }); setShown(PAGE); };

  const filtered = mine || !!store || !!filter.text || !!filter.banks || !!filter.categories || !!filter.kinds;
  const picked = [filter.banks, filter.categories, filter.kinds].filter((p) => p !== null).length;
  const none = [filter.banks, filter.categories, filter.kinds].some((p) => p?.length === 0);

  const toOffer = (c: Campaign): Offer => ({
    campaign: c, value: 0, extraValue: 0, installments: 0, fee: 0, cardIds: matchingCards(c, owned.cards), viaCategory: !!store && !isOwn(c, store) && !c.scope.all_merchants, gap: 0,
  });

  const row = (c: Campaign) => (
    <OfferRow key={c.id} offer={toOffer(c)} figure={headline(c)} caption={caption(c)} today={today} locked={!isEligible(c, owned)} fresh={isNew(c, today)} logo={store ? 'giver' : true} />
  );

  return (
    <div className="browse">
      <h1>Tüm kampanyalar</h1>
      <QuickStores label="Hızlı seçim" picked={store} onPick={pickStore} />
      <form ref={form} className={more ? 'filters open' : 'filters'} onSubmit={(e) => e.preventDefault()}>
        <label className="wide">
          <span>Ara</span>
          <input type="search" placeholder="Mağaza ya da banka ara" value={filter.text} onChange={(e) => change({ text: e.target.value })} />
        </label>
        <div className="scope wide">
          {hasWallet && (
            <div role="group" aria-label="Hangi kampanyalar">
              {([[true, 'Bende olanlar'], [false, 'Hepsi']] as const).map(([v, label]) => (
                <button key={label} type="button" aria-pressed={mine === v} onClick={() => { setMine(v); setShown(PAGE); }}>{label}</button>
              ))}
            </div>
          )}
          <button type="button" className="filters-toggle" aria-expanded={more} onClick={() => setMore(!more)}>
            <span>Filtreler{picked > 0 ? ` (${picked})` : ''}</span>
          </button>
        </div>
        <Picker label="Banka, üyelik" options={BANKS} value={filter.banks} onChange={(banks) => change({ banks })} />
        <Picker label="Sektör" options={CATEGORIES} value={filter.categories} onChange={(categories) => change({ categories })} />
        <Picker label="Kazanç" options={KINDS} value={filter.kinds} onChange={(kinds) => change({ kinds })} />
      </form>

      <p ref={count} className="count" aria-live="polite">{store ? `${store.label} alışverişinde geçen ${list.length} kampanya` : `${list.length} kampanya, bitişi yakın olan önce`}</p>
      {!store && list.length > 0 && <ul className="rows">{list.slice(0, shown).map(row)}</ul>}
      {store && GROUPS.map((g) => {
        const rows = list.slice(0, shown).filter((c) => groupOf(c, store) === g);
        return rows.length > 0 && <section key={g} className="group"><h2>{GROUP_TITLE[g]}</h2><ul className="rows">{rows.map(row)}</ul></section>;
      })}
      <div className="blank">
        {!list.length && <p>{none ? 'Görmek için her filtrede en az bir seçenek işaretle.' : 'Bu seçimlere uyan kampanya yok.'}</p>}
        {!list.length && filtered && <button type="button" onClick={() => { setFilter(NO_FILTER); setMine(false); pickStore(null); }}>Filtreleri temizle</button>}
        {list.length > shown && <button type="button" onClick={() => setShown(shown + PAGE)}>{Math.min(PAGE, list.length - shown)} kampanya daha göster</button>}
      </div>
    </div>
  );
}
