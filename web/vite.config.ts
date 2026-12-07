import { defineConfig } from 'vite';

// Three.js alone is ~700 kB minified; raise the warning threshold accordingly.
// Two pages: the viewer, and the dastgāh explainer (pl-aul.4).
export default defineConfig({
  build: {
    chunkSizeWarningLimit: 1000,
    rollupOptions: { input: { main: 'index.html', dastgah: 'dastgah.html' } },
  },
});
