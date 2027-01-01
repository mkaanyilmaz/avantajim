import { useState, type ReactNode } from 'react';
import { AKBANK_LEVELS, ALLIANZ_LEVELS, cards, NEVER_TROY, OTHER_TROY, type Saved } from '../lib/data';

interface Props { value: Saved; onChange: (w: Saved) => void }

const banks = [...new Set(cards.map((c) => c.bank))];

/** Banka başına kapanır bölüm: içinde seçim varsa açık başlar. */
function Group({ name, count, startOpen, children }: { name: string; count: number; startOpen: boolean; children: ReactNode }) {
  const [open, setOpen] = useState(startOpen);
  return (
    <details className="bank" open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary><span>{name}</span>{count > 0 && <b>{count} seçili</b>}</summary>
      {children}
    </details>
  );
}

export default function WalletPanel({ value, onChange }: Props) {
  const owned = new Map(value.cards.map((c) => [c.id, c]));

  const toggle = (id: string) => onChange({
    ...value,
    cards: owned.has(id) ? value.cards.filter((c) => c.id !== id) : [...value.cards, { id, troy: id === OTHER_TROY }],
  });
  const toggleTroy = (id: string) => onChange({
    ...value, cards: value.cards.map((c) => (c.id === id ? { ...c, troy: !c.troy } : c)),
  });
  const level = (key: 'akbank' | 'allianz', label: string, levels: { id: string; name: string }[]) => (
    <label className="select-row">
      <span>{label}</span>
      <select value={value[key]} onChange={(e) => onChange({ ...value, [key]: e.target.value })}>
        {levels.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
      </select>
    </label>
  );
  const flag = (key: 'avansas' | 'mobildeniz' | 'cepteteb' | 'trendyolPlus' | 'hepsiburadaPremium' | 'ayinEnparalisi' | 'hopi' | 'chippin', label: string) => (
    <div className="card-row">
      <label>
        <input type="checkbox" checked={value[key]} onChange={() => onChange({ ...value, [key]: !value[key] })} />
        <span>{label}</span>
      </label>
    </div>
  );
  const members = [value.akbank !== 'none', value.allianz !== 'none', value.avansas, value.mobildeniz, value.cepteteb, value.trendyolPlus, value.hepsiburadaPremium, value.ayinEnparalisi, value.hopi, value.chippin].filter(Boolean).length;

  return (
    <div className="wallet-body">
      <Group name="Üyelikler" count={members} startOpen>
        {level('allianz', 'Allianz 365 seviyen', ALLIANZ_LEVELS)}
        {level('akbank', 'Akbank Mobil, Mobilin Akbanklısı seviyen', AKBANK_LEVELS)}
        {flag('hopi', 'Hopi')}
        {flag('chippin', 'Chippin')}
        {flag('trendyolPlus', 'Trendyol Plus')}
        {flag('hepsiburadaPremium', 'Hepsiburada Premium')}
        {flag('mobildeniz', 'MobilDeniz (DenizBank müşterisi)')}
        {flag('cepteteb', 'CEPTETEB (TEB müşterisi)')}
        {flag('ayinEnparalisi', 'Ayın Enparalısı (Enpara müşterisi)')}
        {flag('avansas', 'Avansas kurumsal hesap')}
      </Group>
      {banks.map((bank) => {
        const list = cards.filter((c) => c.bank === bank);
        const count = list.filter((c) => owned.has(c.id)).length;
        return (
          <Group key={bank} name={bank} count={count} startOpen={count > 0}>
            {list.map((c) => {
              const mine = owned.get(c.id);
              return (
                <div className="card-row" key={c.id}>
                  <label>
                    <input type="checkbox" checked={!!mine} onChange={() => toggle(c.id)} />
                    <span>{c.name}</span>
                  </label>
                  {mine && c.id !== OTHER_TROY && !NEVER_TROY.has(c.id) && (
                    <label className="troy">
                      <input type="checkbox" checked={mine.troy} onChange={() => toggleTroy(c.id)} />
                      <span>TROY logolu</span>
                    </label>
                  )}
                </div>
              );
            })}
          </Group>
        );
      })}
      <p className="privacy">Seçimlerin yalnızca bu tarayıcıda saklanır. Kart numarası istemeyiz.</p>
    </div>
  );
}
