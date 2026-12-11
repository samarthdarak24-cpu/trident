import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
// Web on 8000, API on 9000 (5173/5000 intentionally avoided — other projects use them).
export default defineConfig({ plugins: [react()], server: { port: 8000, proxy: { '/api': 'http://localhost:9000' } } });
