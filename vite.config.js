import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';
import path from 'path';

// `npm run build` writes public/build (served by FastAPI). For hot reload run `npm run dev`
// and set VITE_DEV_SERVER=http://localhost:5173 in .env.
export default defineConfig(({ command }) => ({
    base: command === 'build' ? '/build/' : '/',
    publicDir: false,
    resolve: {
        alias: { '@': path.resolve('resources/js') },
    },
    build: {
        manifest: 'manifest.json',
        outDir: 'public/build',
        emptyOutDir: true,
        rollupOptions: { input: 'resources/js/app.js' },
    },
    server: { cors: true, origin: 'http://localhost:5173' },
    plugins: [vue({ template: { transformAssetUrls: { base: null, includeAbsolute: false } } })],
}));
