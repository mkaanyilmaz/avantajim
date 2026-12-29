import react from '@astrojs/react';
import { defineConfig } from 'astro/config';
import importScans from './import-scans.mjs';

// Adres ortamdan gelir: yerelde kök, GitHub Pages'te /avantajim/ altında açılır.
export default defineConfig({
  site: process.env.SITE_URL ?? 'http://localhost:4321',
  base: process.env.BASE_PATH || '/',
  integrations: [react(), importScans()],
  devToolbar: { enabled: false },
  vite: { server: { fs: { allow: ['..'] } } },
});
