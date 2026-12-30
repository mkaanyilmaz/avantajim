/** Chrome'un ekleme penceresi; sayfa hazır olmadan gelebildiği için Page.astro yakalayıp saklar. */
export interface InstallEvent extends Event { prompt(): Promise<unknown>; userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }> }
declare global { interface Window { installEvent?: InstallEvent | null } }

const STORAGE_KEY = 'avantajim.ekleme.v1';
const WAIT = 30 * 86_400_000;

/** iPad kendini Mac olarak tanıtır, dokunmatik ekranından anlaşılır. */
export const isApple = (agent: string, touchPoints: number) => /iPhone|iPad|iPod/.test(agent) || (/Macintosh/.test(agent) && touchPoints > 1);

export interface Device { apple: boolean; installed: boolean; canPrompt: boolean; declinedAt: number; now: number }
/** "prompt": telefonun penceresi açılır (Android). "steps": iPhone siteye izin vermez, adımlar gösterilir. null: sorulmaz. */
export function installMode(d: Device): 'prompt' | 'steps' | null {
  if (d.installed || d.now - d.declinedAt < WAIT) return null;
  if (d.canPrompt) return 'prompt';
  return d.apple ? 'steps' : null;
}

export function readDevice(): Device {
  let declinedAt = 0;
  try { declinedAt = Number(localStorage.getItem(STORAGE_KEY)) || 0; } catch { /* gizli pencere */ }
  return {
    apple: isApple(navigator.userAgent, navigator.maxTouchPoints),
    installed: matchMedia('(display-mode: standalone)').matches || (navigator as { standalone?: boolean }).standalone === true,
    canPrompt: !!window.installEvent, declinedAt, now: Date.now(),
  };
}

export function decline() {
  try { localStorage.setItem(STORAGE_KEY, String(Date.now())); } catch { /* gizli pencere */ }
}
