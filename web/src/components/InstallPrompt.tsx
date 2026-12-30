import { useEffect, useState } from 'react';
import { decline, installMode, readDevice } from '../lib/install';

const Share = () => (
  <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
    <path d="M8 9H5v12h14V9h-3M12 15V3M8 6.5 12 2.5l4 4" />
  </svg>
);

/** Telefonda siteyi ana ekrana eklemeyi soran şerit. "Şimdi değil" denirse 30 gün sormaz. */
export default function InstallPrompt() {
  const [mode, setMode] = useState<'prompt' | 'steps' | null>(null);
  const [steps, setSteps] = useState(false);
  useEffect(() => {
    if (!matchMedia('(pointer: coarse)').matches) return;
    const check = () => setMode(installMode(readDevice()));
    const done = () => setMode(null);
    check();
    window.addEventListener('install-ready', check);
    window.addEventListener('appinstalled', done);
    return () => { window.removeEventListener('install-ready', check); window.removeEventListener('appinstalled', done); };
  }, []);
  if (!mode) return null;

  const close = () => { decline(); setMode(null); };
  const add = async () => {
    if (mode === 'steps') { setSteps(true); return; }
    const event = window.installEvent!;
    window.installEvent = null; // Pencere bir kez açılabilir.
    await event.prompt();
    if ((await event.userChoice).outcome === 'dismissed') decline();
    setMode(null);
  };
  return (
    <section className="install" aria-label="Ana ekrana ekleme">
      {steps && mode === 'steps' ? (
        <>
          <ol aria-live="polite">
            <li>Tarayıcının <b>Paylaş</b> <Share /> simgesine dokun.</li>
            <li><b>Ana Ekrana Ekle</b>'yi seç, sonra <b>Ekle</b>'ye bas.</li>
          </ol>
          <p>Simgeden ilk açışında kartlarını bir kez yeniden işaretlemen gerekebilir.</p>
          <div><button type="button" onClick={close}>Tamam</button></div>
        </>
      ) : (
        <>
          <p><b>Avantajım'ı ana ekranına ekleyelim mi?</b> Kasada tek dokunuşla açılır.</p>
          <div>
            <button type="button" onClick={add}>Ekle</button>
            <button type="button" className="plain" onClick={close}>Şimdi değil</button>
          </div>
        </>
      )}
    </section>
  );
}
