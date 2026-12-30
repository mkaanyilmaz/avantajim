import logos from '../../../data/site/logos.json';
import { GIVEN_BY } from '../lib/browse';
import { merchants, normalize } from '../lib/data';
import type { Campaign } from '../lib/engine';

const HAS = new Set<string>(logos);
const NAMES = new Map(merchants.map((m) => [m.id, m.name]));
const BASE = import.meta.env.BASE_URL.replace(/\/?$/, '/');

/** Küçük marka logosu; logosu olmayanda baş harf. Ad hep yanında yazdığı için ekran okuyucuya söylenmez. */
export function Logo({ id, name }: { id: string; name: string }) {
  return (
    <span className="logo" aria-hidden="true">
      {HAS.has(id) ? <img src={`${BASE}logos/${id}.webp`} alt="" width={28} height={28} loading="lazy" decoding="async" /> : name.trim().charAt(0).toLocaleUpperCase('tr')}
    </span>
  );
}

/** Kampanyanın mağazası; mağazası yoksa ya da mağaza zaten seçiliyse kampanyayı veren kurum. */
export function CampaignLogo({ campaign: c, giver }: { campaign: Campaign; giver?: boolean }) {
  const id = giver ? GIVEN_BY[c.bank] : c.scope.merchants[0];
  return id ? <Logo id={id} name={NAMES.get(id) ?? id} /> : <Logo id={bankLogo(c.bank)} name={c.bank} />;
}

export const bankLogo = (bank: string) => `banka-${bank.split(/\s+/).map(normalize).join('-')}`;
