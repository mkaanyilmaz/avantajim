import { useId, useState, type KeyboardEvent } from 'react';
import { normalize, places, type PlaceOption } from '../lib/data';
import { Logo } from './Logo';

interface Props { value: PlaceOption | null; onChange: (p: PlaceOption | null) => void }

export default function PlacePicker({ value, onChange }: Props) {
  const id = useId();
  const [text, setText] = useState(value?.label ?? '');
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);

  const needle = normalize(text);
  // Adı aranan harflerle başlayanlar önce gelir.
  const options = places
    .filter((p) => normalize(p.label).includes(needle))
    .sort((a, b) => Number(normalize(b.label).startsWith(needle)) - Number(normalize(a.label).startsWith(needle)));
  const sectors = places.filter((p) => !p.merchantId);

  const choose = (p: PlaceOption) => { onChange(p); setText(p.label); setOpen(false); };

  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === 'Escape') return setOpen(false);
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      if (!open) return setOpen(true);
      const next = Math.min(Math.max(active + (e.key === 'ArrowDown' ? 1 : -1), 0), options.length - 1);
      setActive(next);
      document.getElementById(`${id}-${next}`)?.scrollIntoView({ block: 'nearest' });
    }
    if (e.key === 'Enter' && open && options[active]) { e.preventDefault(); choose(options[active]); }
  };

  return (
    <div className={value?.merchantId ? 'picker has-logo' : 'picker'}>
      <label htmlFor={id}>Mağaza veya sektör</label>
      <input
        id={id}
        role="combobox"
        aria-expanded={open}
        aria-controls={`${id}-list`}
        aria-autocomplete="list"
        aria-activedescendant={open && options[active] ? `${id}-${active}` : undefined}
        autoComplete="off"
        spellCheck={false}
        placeholder="Boyner, Getir, market…"
        value={text}
        enterKeyHint="next"
        onFocus={(e) => {
          e.target.select(); setActive(0); setOpen(true);
          // Telefonda klavye listeyi örtmesin diye alan yukarı alınır.
          if (matchMedia('(max-width: 619px)').matches) e.target.closest('.picker')?.scrollIntoView({ block: 'start' });
        }}
        onBlur={() => { setOpen(false); if (value) setText(value.label); }}
        onChange={(e) => { setText(e.target.value); setActive(0); setOpen(true); onChange(null); }}
        onKeyDown={onKeyDown}
      />
      {value?.merchantId && <Logo id={value.merchantId} name={value.label} />}
      {open && options.length > 0 && (
        <ul id={`${id}-list`} role="listbox" aria-label="Mağaza ve sektörler">
          {options.map((p, i) => (
            <li
              key={p.key}
              id={`${id}-${i}`}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => { e.preventDefault(); choose(p); }}
              onMouseEnter={() => setActive(i)}
            >
              {p.merchantId && <Logo id={p.merchantId} name={p.label} />}<span>{p.label}</span><small>{p.hint}</small>
            </li>
          ))}
        </ul>
      )}
      {open && options.length === 0 && (
        <div className="picker-empty">
          <p>Bu mağaza henüz listede yok. Sektörünü seçersen genel kampanyalara bakabiliriz.</p>
          <div className="chips">
            {sectors.map((s) => (
              <button key={s.key} type="button" onMouseDown={(e) => e.preventDefault()} onClick={() => choose(s)}>{s.label}</button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
