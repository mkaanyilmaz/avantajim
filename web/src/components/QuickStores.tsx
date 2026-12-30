import { useEffect, useState } from 'react';
import type { PlaceOption } from '../lib/data';
import { countStore, loadCounts, quickStores } from '../lib/quick';
import { Logo } from './Logo';

const BASE = import.meta.env.BASE_URL.replace(/\/?$/, '/');

interface Props {
  label: string;
  /** Verilmezse düğmeler markanın kampanya listesine giden bağlantı olur. */
  onPick?: (store: PlaceOption | null) => void;
  picked?: PlaceOption | null;
}

/** En çok bakılan markalar: tek dokunuşla o markada geçen bütün kampanyalar. */
export default function QuickStores({ label, onPick, picked }: Props) {
  const [stores, setStores] = useState(() => quickStores());
  // Sıra yalnızca sayfa açılırken değişir; dokunurken düğmeler yer değiştirmesin.
  useEffect(() => setStores(quickStores(loadCounts())), []);
  const list = picked && !stores.some((s) => s.key === picked.key) ? [picked, ...stores] : stores;

  return (
    <div className="quick" role="group" aria-label={label}>
      <p>{label}</p>
      <ul>
        {list.map((s) => {
          const face = <><Logo id={s.merchantId!} name={s.label} />{s.label}</>;
          const on = picked?.key === s.key;
          return (
            <li key={s.key}>
              {onPick
                ? <button type="button" aria-pressed={on} onClick={() => { if (!on) countStore(s.merchantId!); onPick(on ? null : s); }}>{face}</button>
                : <a href={`${BASE}tum-kampanyalar/?magaza=${s.merchantId}`} onClick={() => countStore(s.merchantId!)}>{face}</a>}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
