// Site açıkken kampanyaları kendiliğinden günceller:
// - fetch_sites.py Garanti, Akbank, Axess ve TEB'i günde bir okur (arka planda, site beklemez),
// - eklentinin İndirilenler/avantajim klasörüne yazdığı taramalar indiği anda içeri alınır.
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, watch } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const scans = join(homedir(), 'Downloads', 'avantajim');
const CHECK_EVERY = 30 * 60_000; // günü gelmeyen siteye istek atılmaz, kontrol yereldir

const children = new Set();
const python = (script, log) => new Promise((done) => {
  const child = spawn('python', [script], { cwd: root, windowsHide: true, env: { ...process.env, PYTHONIOENCODING: 'utf-8' } });
  children.add(child);
  child.stdout.on('data', (d) => log.info(String(d).trim()));
  child.stderr.on('data', (d) => log.warn(String(d).trim()));
  child.on('error', (e) => { log.warn(`Python çalışmadı: ${e.message}`); children.delete(child); done(false); });
  child.on('close', (code) => { children.delete(child); done(code === 0); });
});
const importAll = async (log) => (await python('tools/import_browser_scan.py', log)) && python('tools/structure_browser.py', log);

export default function importScans() {
  return {
    name: 'tarama-aktarimi',
    hooks: {
      // Hata siteyi durdurmaz: son başarılı veriyle açılır.
      'astro:config:setup': async ({ command, logger }) => {
        const collected = existsSync(scans) || existsSync(join(root, 'data/browser/campaigns.json'));
        if (collected && (command === 'dev' || command === 'build')) await importAll(logger);
      },
      'astro:server:setup': ({ server, logger }) => {
        mkdirSync(scans, { recursive: true });
        let timer; let running = false; let again = false; let closed = false;
        const run = async () => {
          if (running) { again = true; return; }
          running = true;
          await importAll(logger);
          running = false;
          if (again && !closed) { again = false; await run(); }
        };
        // Bir tarama birkaç parça halinde iner; son dosyadan 3 saniye sonra aktarılır.
        const watcher = watch(scans, (_, name) => {
          if (name && !name.endsWith('.json')) return;
          clearTimeout(timer);
          timer = setTimeout(run, 3000);
        });
        watcher.on('error', (e) => logger.warn(`Klasör izlenemiyor: ${e.message}`));

        let fetching = false;
        const collect = async () => {
          if (fetching) return;
          fetching = true;
          await python('tools/fetch_sites.py', logger);
          fetching = false;
          const own = join(root, 'data/browser/scans');
          if (!closed && existsSync(own) && readdirSync(own).length) await run();
        };
        collect();
        const daily = setInterval(collect, CHECK_EVERY);

        server.httpServer?.on('close', () => {
          closed = true;
          clearTimeout(timer);
          clearInterval(daily);
          watcher.close();
          for (const child of children) child.kill();
        });
      },
    },
  };
}
