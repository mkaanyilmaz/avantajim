import { AKBANK_LEVELS, ALLIANZ_LEVELS, cards, EMPTY, type Saved } from './data';

const STORAGE_KEY = 'avantajim.cuzdan.v1';

export function loadWallet(): Saved {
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
      trendyolPlus: !!raw.trendyolPlus,
      hepsiburadaPremium: !!raw.hepsiburadaPremium,
      ayinEnparalisi: !!raw.ayinEnparalisi,
      hopi: !!raw.hopi,
      chippin: !!raw.chippin,
    };
  } catch {
    return EMPTY;
  }
}

export function saveWallet(wallet: Saved) {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(wallet)); } catch { /* gizli pencerede kayıt kapalı olabilir */ }
}
