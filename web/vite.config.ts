import { defineConfig } from 'vite';

// Three.js alone is ~700 kB minified; raise the warning threshold accordingly.
export default defineConfig({
  build: { chunkSizeWarningLimit: 1000 },
});
